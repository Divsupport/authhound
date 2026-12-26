"""ai.py - the only file that talks to the AI. Every other file borrows it."""
import json
import os
import time

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()  # read the secret settings from the .env file

ADDRESS = os.getenv("AI_ADDRESS") or "http://localhost:11434/v1"  # Ollama on your Mac
KEY = os.getenv("AI_KEY") or "ollama"
MODEL = os.getenv("AI_MODEL") or "gemma4:12b"

# max_retries: is the AI busy? Wait a little and try again by itself, 4 times
client = OpenAI(base_url=ADDRESS, api_key=KEY, timeout=180, max_retries=4)
ON_MY_MAC = "11434" in ADDRESS
COMPANY = os.getenv("AI_PROVIDER") or ""  # online only: the one company that may read the notes


def extras():
    """Settings that go with every question."""
    if ON_MY_MAC:
        return {"reasoning_effort": "none"}  # answer straight away, no long thinking
    if "openrouter" not in ADDRESS:
        return {}
    # OpenRouter: only this company, and only if it promises to keep nothing
    rules = {"zdr": True, "data_collection": "deny", "require_parameters": True}
    if COMPANY:
        rules["only"] = [COMPANY]
    return {"extra_body": {"reasoning": {"enabled": False}, "provider": rules}}


def ask(question, model=None, **extra):
    """Send a question. Get back text."""
    model = model or MODEL
    extra = {**extras(), **extra}
    start = time.time()
    reply = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": question}],
        temperature=0,  # 0 = be steady, not creative
        **extra,
    )
    tokens = reply.usage.total_tokens if reply.usage else 0
    with open("ai_log.csv", "a") as file:  # write down how big and how slow it was
        file.write(f"{int(start)},{model},{tokens},{time.time() - start:.2f}\n")
    return reply.choices[0].message.content or ""


def add_form_rules(question, Form):
    """Glue the empty form under the question, so the AI knows which boxes to fill."""
    rules = json.dumps(Form.model_json_schema())
    return question + "\n\nAnswer ONLY with JSON that fits this schema:\n" + rules


def ask_form(question, Form, model=None, tries=3):
    """Send a question. Get back a filled-in form (a Pydantic class)."""
    prompt = add_form_rules(question, Form)
    extra = {}
    if ON_MY_MAC or "openrouter" in ADDRESS:
        extra["response_format"] = {
            "type": "json_schema",
            "json_schema": {"name": "form", "schema": Form.model_json_schema()},
        }
    problem = None
    for _ in range(tries):
        hint = f"\n\nYour last answer was broken: {problem}" if problem else ""
        text = ask(prompt + hint, model, **extra)
        try:
            only_json = text[text.index("{"): text.rindex("}") + 1]
            return Form.model_validate_json(only_json)
        except ValueError as error:  # the form was filled in badly: try again
            problem = str(error)[:300]
    raise RuntimeError(f"The AI could not fill in the form: {problem}")


if __name__ == "__main__":
    print(ask("Say hello in five words."))
