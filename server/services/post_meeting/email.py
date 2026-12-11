"""Deliver session transcripts and summaries through Microsoft Graph."""

import asyncio
import base64
import logging
import os
import urllib.parse
from datetime import datetime

import msal
from core.authentication import generate_review_token
from core.config import settings
from core.http_client import get_http_client
from core.logging_setup import log_step

logger = logging.getLogger(__name__)

LOG_STEP = "EMAIL"


class EmailService:
    def __init__(self):
        self.client_id = settings.MAILER_CLIENT_ID
        self.client_secret = settings.MAILER_CLIENT_SECRET
        self.tenant_id = settings.MAILER_TENANT_ID
        self.sender_email = settings.MAILER_SENDER_EMAIL

        self.authority = f"https://login.microsoftonline.com/{self.tenant_id}"
        self.scope = ["https://graph.microsoft.com/.default"]

        self.logo_url = "https://github.com/jcarpenter-uam/calc-translation/raw/master/clients/web/public/icon.png"
        self.website_url = settings.APP_BASE_URL

        self.app = msal.ConfidentialClientApplication(
            self.client_id,
            authority=self.authority,
            client_credential=self.client_secret,
        )

    def _get_access_token(self):
        """
        Acquires a token for the Graph API using Client Credentials.
        """
        result = self.app.acquire_token_silent(self.scope, account=None)

        if not result:
            result = self.app.acquire_token_for_client(scopes=self.scope)

        if "access_token" in result:
            return result["access_token"]
        else:
            error = result.get("error")
            desc = result.get("error_description")
            raise Exception(f"Could not acquire token: {error} - {desc}")

    async def _read_binary_file(self, path: str) -> bytes:
        def _read() -> bytes:
            with open(path, "rb") as f:
                return f.read()

        return await asyncio.to_thread(_read)

    async def _read_text_file(self, path: str) -> str:
        def _read() -> str:
            with open(path, "r", encoding="utf-8") as f:
                return f.read()

        return await asyncio.to_thread(_read)

    async def _send_graph_email(
        self,
        to_email: str,
        token: str,
        subject: str,
        body_html: str,
        attachment_path: str = None,
        attachment_name: str = None,
    ):
        """
        Async function to send email via Microsoft Graph API.
        """
        with log_step(LOG_STEP):
            try:
                endpoint = f"https://graph.microsoft.com/v1.0/users/{self.sender_email}/sendMail"

                message = {
                    "subject": subject,
                    "body": {"contentType": "HTML", "content": body_html},
                    "from": {"emailAddress": {"address": self.sender_email}},
                    "sender": {"emailAddress": {"address": self.sender_email}},
                    "toRecipients": [{"emailAddress": {"address": to_email}}],
                }

                if attachment_path and os.path.exists(attachment_path):
                    try:
                        file_content = await self._read_binary_file(attachment_path)
                        content_bytes = base64.b64encode(file_content).decode("utf-8")

                        message["attachments"] = [
                            {
                                "@odata.type": "#microsoft.graph.fileAttachment",
                                "name": attachment_name,
                                "contentType": "text/vtt",
                                "contentBytes": content_bytes,
                            }
                        ]
                    except Exception as e:
                        logger.error(
                            f"Failed to process attachment {attachment_path}: {e}"
                        )

                payload = {"message": message, "saveToSentItems": False}

                headers = {
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json",
                }

                client = get_http_client()
                response = await client.post(
                    endpoint, json=payload, headers=headers
                )

                if response.status_code == 202:
                    return True
                else:
                    logger.error(
                        f"Graph API Error ({response.status_code}): {response.text}"
                    )
                    return False

            except Exception as e:
                logger.exception(f"CRITICAL FAILURE sending to {to_email}")
                return False

    async def send_session_transcripts(
        self,
        session_id: str,
        integration: str,
        attendees: list,
        topic: str = None,
        meeting_start_time: datetime = None,
        is_two_way_standalone: bool = False,
    ):
        """
        Iterates through attendees and emails them using the Graph API.
        """
        if not attendees:
            return

        with log_step(LOG_STEP):
            try:
                token = await asyncio.to_thread(self._get_access_token)
            except Exception as e:
                logger.error(f"Failed to acquire Graph access token for batch send: {e}")
                return

            safe_session_id = urllib.parse.quote(session_id, safe="")
            output_dir = os.path.join("output", integration, safe_session_id)

            platform_name = integration.title() if integration else "Meeting"

            logger.info(
                f"Distributing transcripts and summaries to {len(attendees)} attendees for session {session_id}..."
            )

            tasks = []

            for row in attendees:
                user_id = row.get("id")
                email = row.get("email")
                pref_lang = row.get("language_code") or "en"

                if not email:
                    continue

                transcript_candidates = (
                    ["transcript_two_way.vtt", f"transcript_{pref_lang}.vtt", "transcript_en.vtt"]
                    if is_two_way_standalone
                    else [f"transcript_{pref_lang}.vtt", "transcript_en.vtt", "transcript_two_way.vtt"]
                )
                vtt_filename = next(
                    (
                        name
                        for name in transcript_candidates
                        if os.path.exists(os.path.join(output_dir, name))
                    ),
                    None,
                )
                vtt_path = os.path.join(output_dir, vtt_filename) if vtt_filename else ""

                summary_candidates = [
                    f"summary_{pref_lang}.txt",
                    "summary_en.txt",
                    "summary_two_way.txt",
                ]
                summary_filename = next(
                    (
                        name
                        for name in summary_candidates
                        if os.path.exists(os.path.join(output_dir, name))
                    ),
                    None,
                )
                summary_path = (
                    os.path.join(output_dir, summary_filename)
                    if summary_filename
                    else ""
                )

                summary_content = "<p><i>No summary available.</i></p>"

                if os.path.exists(summary_path):
                    try:
                        raw_summary = await self._read_text_file(summary_path)
                        summary_content = raw_summary.replace("\n", "<br>")
                    except Exception as e:
                        logger.warning(
                            f"Failed to read summary file {summary_path}: {e}"
                        )

                if os.path.exists(vtt_path):
                    ref_time = (
                        meeting_start_time if meeting_start_time else datetime.now()
                    )

                    meeting_date = ref_time.strftime("%B %d, %Y")
                    formatted_time = f"{ref_time.hour % 12 or 12}:{ref_time:%M %p}"

                    tz_name = ref_time.strftime("%Z") or ref_time.strftime("%z")

                    meeting_full_string = (
                        f"{meeting_date} at {formatted_time} ({tz_name})"
                    )

                    if topic:
                        subject = f"Summary & Transcript: {topic} ({platform_name}) - {meeting_full_string}"
                    else:
                        subject = f"Summary & Transcript: {platform_name} - {meeting_full_string}"

                    review_html = ""
                    if user_id:
                        review_token = generate_review_token(
                            user_id=user_id,
                            session_id=session_id,
                        )
                        review_link = f"{self.website_url}/review?token={urllib.parse.quote(review_token, safe='')}"
                        review_html = f"""
                                <div style="margin: 22px 0; padding: 16px; background-color: #f9fafb; border: 1px solid #e5e7eb; border-radius: 8px;">
                                    <p style="margin: 0 0 12px 0;"><strong>How did I do?</strong> Please rate this meeting experience and leave feedback directly to the developer.</p>
                                    <a href="{review_link}" style="display: inline-block; background-color: #2563eb; color: #ffffff; text-decoration: none; padding: 10px 14px; border-radius: 6px; font-weight: 600;">
                                        Leave a review
                                    </a>
                                </div>
                        """

                    body = f"""
                    <html>
                    <body style="font-family: Arial, sans-serif; color: #333;">
                        <div style="background-color: #f4f4f4; padding: 20px;">
                            <div style="background-color: #ffffff; padding: 20px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1);">

                                <div style="text-align: center; margin-bottom: 30px; border-bottom: 1px solid #eee; padding-bottom: 20px;">
                                    <a href="{self.website_url}" target="_blank">
                                        <img src="{self.logo_url}" 
                                         alt="Calc-Translation Logo" 
                                         width="150" 
                                         height="150" 
                                         style="width: 150px; height: 150px; display: inline-block; border: 0; -ms-interpolation-mode: bicubic;">
                                    </a>
                                </div>

                                <p>Thank you for using Calc-Translation,</p>
                                <p>Attached is the full transcript for your <strong>{platform_name}</strong> meeting on <strong>{meeting_full_string}</strong>.</p>
                                <br>

                                <h2 style="color: #2c3e50; margin-top: 0;">Meeting Summary</h2>
                                <div style="background-color: #f9f9f9; padding: 15px; border-left: 4px solid #007bff; margin: 15px 0;">
                                    {summary_content}
                                </div>

                                {review_html}
                                
                                <hr style="border: 0; border-top: 1px solid #eee; margin: 20px 0;">

                                <p style="text-align: center; font-size: 12px; color: #777; margin: 15px 0;">
                                    This is an automated email please do reply directly to this mailbox
                                </p>
                                
                                <p style="font-size: 11px; color: #95a5a6; font-style: italic; text-align: center; margin-top: 30px; margin-bottom: 5px;">
                                    * Disclaimer: This summary was generated by AI and may contain errors. Please refer to the attached transcript for the exact record.
                                </p>
                                <br>
                                <div style="text-align: center; margin-top: 20px;">
                                    <a href="{self.website_url}" style="font-size: 12px; color: #007bff; text-decoration: none;">
                                        Visit Calc-Translation
                                    </a>
                                </div>
                            </div>
                        </div>
                    </body>
                    </html>
                    """

                    tasks.append(
                        self._send_graph_email(
                            email,
                            token,
                            subject,
                            body,
                            vtt_path,
                            vtt_filename,
                        )
                    )
                else:
                    logger.warning(
                        f"No transcript found for {email} (checked {pref_lang}, en, and two_way). Skipping email."
                    )

            if tasks:
                await asyncio.gather(*tasks)
                logger.info(f"Finished sending {len(tasks)} emails.")
