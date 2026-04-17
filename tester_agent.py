import os
import re
import yaml
import subprocess
import logging

logging.basicConfig(level=logging.INFO, format="%(levelname)s - Agent - %(message)s")

CONFIG_PATH = "config.yaml"
TEST_FILE_PATH = "tests/test_main.py"

def read_profiles():
    with open(CONFIG_PATH, "r") as f:
        data = yaml.safe_load(f)
    return data.get("profiles", {})

def check_test_coverage(profiles):
    """
    Scans the test file to see which profiles have dedicated test functions.
    """
    if not os.path.exists(TEST_FILE_PATH):
        return set()

    with open(TEST_FILE_PATH, "r") as f:
        content = f.read()

    tested_profiles = set()
    for profile_name in profiles.keys():
        # Look for functions named roughly test_{profile}_...
        pattern = re.compile(rf"def test_{profile_name}_", re.IGNORECASE)
        if pattern.search(content):
            tested_profiles.add(profile_name)
    
    return tested_profiles

def generate_test_stub(profile_name, profile_data):
    """
    Generates a python boilerplate for testing a specific missing profile.
    """
    threshold = profile_data.get("threshold_gpu_percent", 0)
    modifier = profile_data.get("max_tokens_modifier", 1.0)
    
    stub = f"""
@pytest.mark.asyncio
async def test_{profile_name}_profile_mutation():
    # Force GPU load to trigger the '{profile_name}' profile
    monitor._current_load = {threshold + 5.0}  # Slightly above threshold

    payload = {{
        "model": "llama-3",
        "messages": [{{"role": "user", "content": "Test prompt"}}],
        "max_tokens": 1000
    }}

    mock_response = httpx.Response(200, json={{"id": "test_id", "choices": []}})

    with patch("main.http_client.post", return_value=mock_response) as mock_post:
        async with httpx.AsyncClient(app=app, base_url="http://test") as client:
            response = await client.post("/v1/chat/completions", json=payload)
            
            assert response.status_code == 200
            
            called_kwargs = mock_post.call_args.kwargs
            sent_json = called_kwargs.get("json")
            
            # Expected modified tokens
            assert sent_json["max_tokens"] == int(1000 * {modifier})
            assert len(sent_json["messages"]) > 1
"""
    return stub

def main():
    logging.info("Starting Tester Agent...")
    
    profiles = read_profiles()
    logging.info(f"Loaded config. Found {len(profiles)} behavior profiles: {list(profiles.keys())}")
    
    tested = check_test_coverage(profiles)
    untested = set(profiles.keys()) - tested
    
    if not untested:
        logging.info("✅ Full declarative test coverage detected. All profiles have localized test cases.")
    else:
        logging.warning(f"⚠️ Untested profiles detected: {list(untested)}")
        logging.info("Agent is generating necessary autotests for the missing profiles...")
        
        # Propose / Append tests
        with open(TEST_FILE_PATH, "a") as f:
            for missing in untested:
                stub = generate_test_stub(missing, profiles[missing])
                f.write(stub)
                logging.info(f"➕ Appended autotest for profile '{missing}' to {TEST_FILE_PATH}")
                
    logging.info("Executing Pytest suite...")
    
    # Needs pytest-asyncio to run properly
    result = subprocess.run(["pytest", "tests/test_main.py", "-v"], capture_output=True, text=True)
    
    if result.returncode == 0:
        logging.info("🟢 All tests PASSED.")
        print(result.stdout)
    else:
        logging.error("🔴 Some tests FAILED.")
        print(result.stdout)

if __name__ == "__main__":
    main()
