import asyncio
import os
import re
from slack_bolt.async_app import AsyncApp
from slack_bolt.adapter.socket_mode.async_handler import AsyncSocketModeHandler
from slack_sdk.web.async_client import AsyncWebClient


class SlackBot:
    def __init__(self):
        self._app = AsyncApp(token=os.environ["SLACK_BOT_TOKEN"])
        self._handler = None
        self._channel: str = os.environ.get("SLACK_CHANNEL", "#form-review")
        self._pending: dict = {}
        self._register_actions()

    def _register_actions(self):
        app = self._app
        pending = self._pending

        @app.action(re.compile(r"^select_option_"))
        async def on_option(ack, action, body, client):
            await ack()
            ts = body["message"]["ts"]
            value = action["value"]
            await client.chat_update(
                channel=body["channel"]["id"],
                ts=ts,
                text=f"✅ 選択: *{value}*",
                blocks=[],
            )
            if ts in pending and not pending[ts].done():
                pending[ts].set_result(value)

        @app.action("confirm_yes")
        async def on_yes(ack, body, client):
            await ack()
            ts = body["message"]["ts"]
            await client.chat_update(
                channel=body["channel"]["id"],
                ts=ts,
                text="✅ *送信しました*",
                blocks=[],
            )
            if ts in pending and not pending[ts].done():
                pending[ts].set_result("yes")

        @app.action("confirm_no")
        async def on_no(ack, body, client):
            await ack()
            ts = body["message"]["ts"]
            await client.chat_update(
                channel=body["channel"]["id"],
                ts=ts,
                text="🚫 *中止しました*",
                blocks=[],
            )
            if ts in pending and not pending[ts].done():
                pending[ts].set_result("no")

    async def connect(self):
        self._handler = AsyncSocketModeHandler(
            self._app, os.environ["SLACK_APP_TOKEN"]
        )
        await self._handler.connect_async()

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    async def _post(self, blocks: list, text: str = "") -> str:
        client = AsyncWebClient(token=os.environ["SLACK_BOT_TOKEN"])
        res = await client.chat_postMessage(
            channel=self._channel,
            text=text,
            blocks=blocks,
        )
        return res["ts"]

    async def _wait_for(self, ts: str, timeout: int = 600) -> str:
        loop = asyncio.get_event_loop()
        future = loop.create_future()
        self._pending[ts] = future
        try:
            return await asyncio.wait_for(asyncio.shield(future), timeout=timeout)
        finally:
            self._pending.pop(ts, None)

    # ------------------------------------------------------------------
    # Public methods
    # ------------------------------------------------------------------

    async def ask_selection(self, url: str, label: str, options: list, index: int) -> str:
        """ラジオ・セレクト問わず選択肢をSlackに表示して選んでもらう"""
        buttons = []
        for i, opt in enumerate(options):
            buttons.append({
                "type": "button",
                "text": {"type": "plain_text", "text": opt[:75]},
                "value": opt,
                "action_id": f"select_option_{index}_{i}",
            })

        # Slackのactionsブロックは1つにつき最大25ボタン
        blocks = [
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": f"*{label}* を選択してください\n{url}",
                },
            },
            {"type": "actions", "elements": buttons[:25]},
        ]
        ts = await self._post(blocks=blocks, text=f"{label}の選択")
        return await self._wait_for(ts)

    async def ask_confirmation(self, url: str, filled: dict, unmatched: list, selections: list) -> str:
        sel_lines = "\n".join(
            f"• *{s['label']}:* {s['selected']}" for s in selections if s.get("selected")
        )
        fields_text = "\n".join(f"• *{k}:* {v}" for k, v in filled.items())
        unmatched_text = (
            f"\n\n⚠️ *未入力項目:* {', '.join(unmatched)}" if unmatched else ""
        )

        body = ""
        if sel_lines:
            body += f"*選択項目:*\n{sel_lines}\n\n"
        if fields_text:
            body += f"*入力項目:*\n{fields_text}"
        body += unmatched_text

        blocks = [
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": f"*送信確認* | {url}\n\n{body}",
                },
            },
            {
                "type": "actions",
                "elements": [
                    {
                        "type": "button",
                        "text": {"type": "plain_text", "text": "✅ Yes（送信）"},
                        "style": "primary",
                        "value": "yes",
                        "action_id": "confirm_yes",
                    },
                    {
                        "type": "button",
                        "text": {"type": "plain_text", "text": "🚫 No（中止）"},
                        "style": "danger",
                        "value": "no",
                        "action_id": "confirm_no",
                    },
                ],
            },
        ]
        ts = await self._post(blocks=blocks, text="送信確認")
        return await self._wait_for(ts)

    async def notify_submitted(self, url: str):
        await self._post(
            text=f"✅ 送信完了 | {url}",
            blocks=[
                {
                    "type": "section",
                    "text": {"type": "mrkdwn", "text": f"✅ *送信完了*\n{url}"},
                }
            ],
        )

    async def notify_cancelled(self, url: str):
        await self._post(
            text=f"🚫 中止 | {url}",
            blocks=[
                {
                    "type": "section",
                    "text": {"type": "mrkdwn", "text": f"🚫 *中止しました*\n{url}"},
                }
            ],
        )

    async def notify_error(self, url: str, error: str):
        await self._post(
            text=f"❌ エラー | {url}",
            blocks=[
                {
                    "type": "section",
                    "text": {
                        "type": "mrkdwn",
                        "text": f"❌ *エラーが発生しました*\n{url}\n```{error}```",
                    },
                }
            ],
        )
