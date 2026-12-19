def fix_provider_health():
    import json
    path = 'data/provider_health.json'
    with open(path, 'r') as f:
        health = json.load(f)
    # Boost groq/ollama local
    for p in ['groq', 'ollama']:
        health[p]['success_rate'] = 1.0
        health[p]['last_check_ok'] = 1
        health[p]['consecutive_failures'] = 0
    # Demote cloud if issues
    for p in ['openrouter', 'cloudflare']:
        if health[p]['success_rate'] < 0.8:
            health[p]['success_rate'] = 0.3
    with open(path, 'w') as f:
        json.dump(health, f, indent=2)
    print("FIXED provider_health.json: boosted groq/ollama")

def fix_helx_timeouts():
    import re
    path = "helxai/server/server.py"
    with open(path, 'r') as f:
        content = f.read()
    # Increase all timeouts to 60s
    content = re.sub(r'timeout=\s*(\d+)', 'timeout=60', content)
    with open(path, 'w') as f:
        f.write(content)
    print("FIXED helxai/server/server.py timeouts to 60s")

