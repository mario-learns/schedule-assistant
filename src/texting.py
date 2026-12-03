"""Sending SMS through AWS End User Messaging SMS."""

import logging

import boto3

import config

log = logging.getLogger(__name__)
_sms = boto3.client("pinpoint-sms-voice-v2")


def send_text(to_phone: str, body: str) -> None:
    log.info("Texting %s: %s", to_phone, body)
    _sms.send_text_message(
        DestinationPhoneNumber=to_phone,
        OriginationIdentity=config.ORIGINATION_IDENTITY,
        MessageBody=body,
        MessageType="TRANSACTIONAL",
    )
