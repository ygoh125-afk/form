import asyncio
from playwright.async_api import async_playwright, Page, Browser, BrowserContext
from field_matcher import match_field

CONTACT_LINK_KEYWORDS = [
    "お問い合わせ", "お問合せ", "お問合わせ", "問い合わせ",
    "コンタクト", "contact", "inquiry", "ご相談",
]

SKIP_OPTIONS = {"", "選択してください", "---", "──────", "選択", "----"}


class BrowserAutomation:
    def __init__(self):
        self._playwright = None
        self._browser: Browser = None
        self._context: BrowserContext = None
        self.page: Page = None

    async def setup(self, headless: bool = False):
        self._playwright = await async_playwright().start()
        self._browser = await self._playwright.chromium.launch(headless=headless)
        self._context = await self._browser.new_context(
            locale="ja-JP",
            user_agent=(
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
        )
        self.page = await self._context.new_page()

    async def teardown(self):
        await self._browser.close()
        await self._playwright.stop()

    # ------------------------------------------------------------------
    # お問い合わせフォームを見つける
    # ------------------------------------------------------------------

    async def find_contact_form(self, url: str) -> dict:
        page = self.page
        from urllib.parse import urlparse
        self._base_domain = urlparse(url).netloc

        await page.goto(url, wait_until="domcontentloaded", timeout=30_000)
        await page.wait_for_timeout(2_000)

        has_form = await page.locator("form").count() > 0
        if not has_form:
            clicked = await self._click_contact_link()
            if clicked:
                await page.wait_for_load_state("domcontentloaded", timeout=15_000)
                await page.wait_for_timeout(1_500)

        selections = await self._detect_all_selections()
        return {"selections": selections}

    async def _click_contact_link(self) -> bool:
        from urllib.parse import urlparse
        page = self.page
        for keyword in CONTACT_LINK_KEYWORDS:
            links = page.locator(f'a:has-text("{keyword}")')
            count = await links.count()
            for i in range(count):
                link = links.nth(i)
                href = (await link.get_attribute("href")) or ""
                if href.startswith("/") or urlparse(href).netloc == self._base_domain:
                    await link.click()
                    return True
        for keyword in CONTACT_LINK_KEYWORDS:
            links = page.locator(f'a:has-text("{keyword}")')
            count = await links.count()
            if count > 0:
                await links.first.click()
                return True
        return False

    # ------------------------------------------------------------------
    # 選択肢の検出
    # ------------------------------------------------------------------

    async def _detect_all_selections(self) -> list:
        page = self.page
        selections = []

        if await page.locator("form").count() == 0:
            return []

        form = page.locator("form").first
        added_names = set()

        for input_type in ["radio", "checkbox"]:
            inputs = form.locator(f'input[type="{input_type}"]')
            count = await inputs.count()
            groups = {}
            group_order = []
            for i in range(count):
                inp = inputs.nth(i)
                name = (await inp.get_attribute("name")) or f"__group_{i}"
                value = (await inp.get_attribute("value")) or ""
                option_label = await self._option_label(inp, value)
                if name not in groups:
                    groups[name] = []
                    group_order.append(name)
                groups[name].append(option_label or value)

            for name in group_order:
                if name in added_names:
                    continue
                options = [l for l in groups[name] if l]
                if not options:
                    continue
                group_label = await self._group_label(name, input_type)
                added_names.add(name)
                selections.append({
                    "type": input_type,
                    "name": name,
                    "label": group_label or name,
                    "options": options,
                    "selected": None,
                })

        selects = form.locator("select")
        count = await selects.count()
        for i in range(count):
            select = selects.nth(i)
            if not await select.is_visible():
                continue
            label = await self._label_of(select)
            options = [
                o.strip()
                for o in await select.locator("option").all_text_contents()
                if o.strip() not in SKIP_OPTIONS
            ]
            if len(options) >= 2:
                selections.append({
                    "type": "select",
                    "name": None,
                    "label": label or f"選択項目{i+1}",
                    "options": options,
                    "selected": None,
                })

        return selections

    async def _option_label(self, element, value: str) -> str:
        """ラジオ/チェックの各選択肢ラベルを取得"""
        el_id = await element.get_attribute("id")
        if el_id:
            lbl = self.page.locator(f'label[for="{el_id}"]')
            if await lbl.count() > 0:
                text = await lbl.first.evaluate("""el => {
                    const clone = el.cloneNode(true);
                    clone.querySelectorAll('input').forEach(e => e.remove());
                    return (clone.innerText || clone.textContent || '').trim();
                }""")
                if text:
                    return text

        text = await element.evaluate("""el => {
            const parent = el.parentElement;
            if (!parent) return '';
            const clone = parent.cloneNode(true);
            clone.querySelectorAll('input').forEach(e => e.remove());
            return (clone.innerText || clone.textContent || '').trim();
        }""")
        return text or value

    async def _group_label(self, input_name: str, input_type: str) -> str:
        """ラジオ/チェックボックスグループのセクション見出しを取得"""
        page = self.page

        # fieldset > legend
        try:
            legend = page.locator(f'fieldset:has(input[name="{input_name}"]) legend')
            if await legend.count() > 0:
                return (await legend.first.inner_text()).strip()
        except Exception:
            pass

        # 全inputを含む共通祖先の親要素からinputを除いたテキストを取得
        first_inp = page.locator(f'input[type="{input_type}"][name="{input_name}"]').first
        if await first_inp.count() == 0:
            return ""

        text = await first_inp.evaluate("""(el) => {
            const name = el.name;
            const type = el.type;
            let node = el.parentElement;
            while (node) {
                const all = node.querySelectorAll(`input[type="${type}"][name="${name}"]`);
                if (all.length > 1) {
                    const parent = node.parentElement;
                    if (parent) {
                        const clone = parent.cloneNode(true);
                        clone.querySelectorAll('input, textarea, select').forEach(e => e.remove());
                        const t = (clone.innerText || clone.textContent || '').trim();
                        if (t.length > 0 && t.length < 100) return t;
                    }
                    break;
                }
                node = node.parentElement;
            }
            return '';
        }""")

        return text or ""

    # ------------------------------------------------------------------
    # 選択肢を選ぶ
    # ------------------------------------------------------------------

    async def select_option(self, sel: dict, value: str):
        page = self.page

        if sel["type"] in ("radio", "checkbox"):
            inputs = page.locator(f'input[type="{sel["type"]}"][name="{sel["name"]}"]')
            count = await inputs.count()
            for i in range(count):
                inp = inputs.nth(i)
                inp_value = (await inp.get_attribute("value")) or ""
                label = await self._option_label(inp, inp_value)
                if value == inp_value or value in label or label in value:
                    await inp.check()
                    await page.wait_for_timeout(500)
                    return

        elif sel["type"] == "select":
            selects = page.locator("select")
            count = await selects.count()
            for i in range(count):
                select = selects.nth(i)
                options = await select.locator("option").all_text_contents()
                if value in [o.strip() for o in options]:
                    await select.select_option(label=value)
                    await page.wait_for_timeout(500)
                    return

        for selector in [
            f'a:has-text("{value}")',
            f'button:has-text("{value}")',
            f'li:has-text("{value}")',
        ]:
            el = page.locator(selector).first
            if await el.count() > 0:
                await el.click()
                await page.wait_for_load_state("domcontentloaded", timeout=10_000)
                await page.wait_for_timeout(1_000)
                return

    # ------------------------------------------------------------------
    # フォームを入力する
    # ------------------------------------------------------------------

    async def fill_form(self, data: dict) -> tuple:
        page = self.page
        filled = {}
        unmatched = []

        form = page.locator("form").first

        # テキスト系 input
        inputs = form.locator(
            'input[type="text"], input[type="email"], input[type="tel"],'
            ' input[type="url"], input:not([type])'
        )
        count = await inputs.count()
        for i in range(count):
            inp = inputs.nth(i)
            if not await inp.is_visible():
                continue
            label = await self._label_of(inp)
            if not label:
                continue
            column = match_field(label)
            value = self._resolve_value(column, data)
            if value is not None:
                await inp.fill(value)
                filled[label] = value
            elif column is None:
                unmatched.append(label)

        # textarea
        textareas = form.locator("textarea")
        count = await textareas.count()
        for i in range(count):
            ta = textareas.nth(i)
            if not await ta.is_visible():
                continue
            label = await self._label_of(ta)
            column = match_field(label or "")
            value = self._resolve_value(column, data)
            if value is not None:
                await ta.fill(value)
                filled[label or "（テキストエリア）"] = value
            elif column is None and label:
                unmatched.append(label)

        await page.wait_for_timeout(500)
        return filled, unmatched

    def _resolve_value(self, column, data: dict):
        if column is None:
            return None
        if column == "姓名_姓":
            full = data.get("姓名", "")
            parts = full.split()
            return parts[0] if parts else full
        if column == "姓名_名":
            full = data.get("姓名", "")
            parts = full.split()
            return parts[1] if len(parts) > 1 else ""
        value = data.get(column, "")
        return value if value else None

    # ------------------------------------------------------------------
    # フォームを送信する
    # ------------------------------------------------------------------

    async def submit_form(self):
        page = self.page
        btn = page.locator('button[type="submit"], input[type="submit"]').first
        await btn.click()
        await page.wait_for_load_state("domcontentloaded", timeout=15_000)

    # ------------------------------------------------------------------
    # ラベル取得（テキスト入力用）
    # ------------------------------------------------------------------

    async def _label_of(self, element) -> str:
        page = self.page

        # label[for="id"] または label[for="name"]
        for attr_name in ["id", "name"]:
            attr_val = await element.get_attribute(attr_name)
            if attr_val:
                lbl = page.locator(f'label[for="{attr_val}"]')
                if await lbl.count() > 0:
                    text = await lbl.first.evaluate("""el => {
                        const clone = el.cloneNode(true);
                        clone.querySelectorAll('input, textarea, select').forEach(e => e.remove());
                        return (clone.innerText || clone.textContent || '').trim();
                    }""")
                    if text:
                        return text

        # aria-label
        aria = await element.get_attribute("aria-label")
        if aria:
            return aria.strip()

        # 祖先要素を遡ってinputを除いたテキストを取得（CF7など対応）
        text = await element.evaluate("""el => {
            let node = el.parentElement;
            let maxLevels = 6;
            while (node && maxLevels > 0) {
                const clone = node.cloneNode(true);
                clone.querySelectorAll('input, textarea, select, button').forEach(e => e.remove());
                const t = (clone.innerText || clone.textContent || '').trim();
                if (t.length > 0 && t.length < 200) return t;
                node = node.parentElement;
                maxLevels--;
            }
            return '';
        }""")
        return text or ""
