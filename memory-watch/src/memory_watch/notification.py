import requests


def send_notification_to_slack(title: str, text: str, url: str) -> None:
    content = title + "\n```" + text + "```"

    response = requests.post(url, json={"text": content}, timeout=10)
    response.raise_for_status()
