import requests


def send_notification_to_slack(text: str, date: str, url: str) -> None:
    title = f"*Over-requested RAM - {date}*"
    content = title + "\n```" + text + "```"

    response = requests.post(url, json={"text": content}, timeout=10)
    response.raise_for_status()
