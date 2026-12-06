import json
import os
import urllib.error
import urllib.request


def get_llm_config():
    provider = (os.environ.get('CAMPUSMIND_LLM_PROVIDER') or 'auto').strip().lower()
    api_key = (
        os.environ.get('CAMPUSMIND_LLM_API_KEY')
        or os.environ.get('OPENAI_API_KEY')
        or os.environ.get('GEMINI_API_KEY')
        or ''
    ).strip()

    if provider == 'auto':
        if os.environ.get('GEMINI_API_KEY') and not os.environ.get('OPENAI_API_KEY'):
            provider = 'gemini'
        elif api_key:
            provider = 'openai'
        else:
            provider = 'none'

    default_model = 'gemini-2.5-flash' if provider == 'gemini' else 'gpt-4o-mini'
    model = (os.environ.get('CAMPUSMIND_LLM_MODEL') or default_model).strip()
    base_url = (os.environ.get('CAMPUSMIND_LLM_BASE_URL') or 'https://api.openai.com/v1').strip().rstrip('/')

    return {
        'provider': provider,
        'api_key': api_key,
        'model': model,
        'base_url': base_url,
        'configured': bool(api_key and provider in ('openai', 'gemini')),
    }


def call_configured_llm(system_prompt, user_prompt, history=None, timeout=18):
    """
    Call a configurable pretrained LLM API (OpenAI-compatible or Google Gemini)
    using environment variables. Returns (text, engine_label) or (None, None) if unconfigured/unavailable.
    """
    cfg = get_llm_config()
    if not cfg['configured']:
        return None, None

    history = history or []

    if cfg['provider'] == 'openai':
        messages = [{'role': 'system', 'content': system_prompt}]
        for h in history[-6:]:
            messages.append({'role': h['role'], 'content': h['content']})
        messages.append({'role': 'user', 'content': user_prompt})

        payload = json.dumps({
            'model': cfg['model'],
            'messages': messages,
            'temperature': 0.35,
            'max_tokens': 700,
        }).encode('utf-8')
        req = urllib.request.Request(
            f"{cfg['base_url']}/chat/completions",
            data=payload,
            headers={
                'Content-Type': 'application/json',
                'Authorization': f"Bearer {cfg['api_key']}",
            },
            method='POST',
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = json.loads(resp.read().decode('utf-8'))
                content = data['choices'][0]['message']['content'].strip()
                if content:
                    return content, f"LLM ({cfg['model']}) + RAG"
        except (urllib.error.URLError, KeyError, IndexError, ValueError, TimeoutError):
            return None, None

    elif cfg['provider'] == 'gemini':
        contents = []
        for h in history[-6:]:
            role = 'model' if h['role'] == 'assistant' else 'user'
            contents.append({'role': role, 'parts': [{'text': h['content']}]})
        contents.append({'role': 'user', 'parts': [{'text': user_prompt}]})

        payload = json.dumps({
            'system_instruction': {'parts': [{'text': system_prompt}]},
            'contents': contents,
            'generationConfig': {'temperature': 0.35, 'maxOutputTokens': 700},
        }).encode('utf-8')
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{cfg['model']}:generateContent?key={cfg['api_key']}"
        req = urllib.request.Request(
            url,
            data=payload,
            headers={'Content-Type': 'application/json'},
            method='POST',
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = json.loads(resp.read().decode('utf-8'))
                parts = data['candidates'][0]['content']['parts']
                content = ''.join(p.get('text', '') for p in parts).strip()
                if content:
                    return content, f"Gemini ({cfg['model']}) + RAG"
        except (urllib.error.URLError, KeyError, IndexError, ValueError, TimeoutError):
            return None, None

    return None, None
