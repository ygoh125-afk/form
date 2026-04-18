import asyncio
import os
from dotenv import load_dotenv

load_dotenv()

from sheets import read_spreadsheet
from browser import BrowserAutomation
from slack_bot import SlackBot


async def process_url(url: str, row: dict, browser: BrowserAutomation, bot: SlackBot):
    print(f"  → フォームを探しています...")
    form_info = await browser.find_contact_form(url)
    selections = form_info.get("selections", [])

    # ラジオ・セレクト全項目をSlackで選択
    for i, sel in enumerate(selections):
        print(f"  → 選択肢検出: [{sel['label']}] {sel['options']}")
        chosen = await bot.ask_selection(url, sel["label"], sel["options"], i)
        sel["selected"] = chosen
        print(f"  → 選択: {chosen}")
        await browser.select_option(sel, chosen)
        await asyncio.sleep(1)

    print("  → フォームに入力しています...")
    filled, unmatched = await browser.fill_form(row)

    if unmatched:
        print(f"  → 未入力項目: {unmatched}")

    print("  → Slackで確認を待っています...")
    decision = await bot.ask_confirmation(url, filled, unmatched, selections)

    if decision == "yes":
        await browser.submit_form()
        await bot.notify_submitted(url)
        print("  → 送信完了")
    else:
        await bot.notify_cancelled(url)
        print("  → 中止しました")


async def main():
    bot = SlackBot()
    await bot.connect()
    print("✅ Slack botに接続しました")

    rows = read_spreadsheet()
    print(f"📋 {len(rows)} 件のURLを処理します\n")

    browser = BrowserAutomation()
    await browser.setup(headless=False)

    try:
        for i, row in enumerate(rows, 1):
            url = row.get("url", "")
            if not url:
                continue

            print(f"[{i}/{len(rows)}] {url}")
            browser.page = await browser._context.new_page()
            try:
                await process_url(url, row, browser, bot)
            except Exception as e:
                print(f"  ❌ エラー: {e}")
                await bot.notify_error(url, str(e))
            finally:
                await browser.page.close()

            if i < len(rows):
                await asyncio.sleep(3)

    finally:
        await browser.teardown()
        print("\n✅ すべての処理が完了しました")


if __name__ == "__main__":
    asyncio.run(main())
