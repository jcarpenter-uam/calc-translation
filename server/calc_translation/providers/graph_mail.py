"""Send email with app credentials through Microsoft Graph."""

import asyncio
import base64
import logging
import os

import msal

from calc_translation.config import settings
from calc_translation.observability.logging_setup import log_step
from .http_client import get_http_client

logger = logging.getLogger(__name__)
LOG_STEP = "EMAIL"


class GraphMailer:
    def __init__(self):
        self.client_id = settings.MAILER_CLIENT_ID
        self.client_secret = settings.MAILER_CLIENT_SECRET
        self.tenant_id = settings.MAILER_TENANT_ID
        self.sender_email = settings.MAILER_SENDER_EMAIL

        self.authority = f"https://login.microsoftonline.com/{self.tenant_id}"
        self.scope = ["https://graph.microsoft.com/.default"]

        self.app = msal.ConfidentialClientApplication(
            self.client_id,
            authority=self.authority,
            client_credential=self.client_secret,
        )

    def get_access_token(self):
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

    async def send(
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
                        f"Graph API Error ({response.status_code})"
                    )
                    return False

            except Exception as e:
                logger.exception(f"CRITICAL FAILURE sending to {to_email}")
                return False
