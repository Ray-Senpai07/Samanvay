"""Bhashini ASR (speech -> text), used only if credentials are in .env.

Flow per Bhashini's API docs (dibd-bhashini.gitbook.io/bhashini-apis):
 1. Pipeline Config call  -> POST getModelsPipeline with headers userID + ulcaApiKey.
    Response gives serviceId, callbackUrl, and inferenceApiKey {name, value}.
 2. Pipeline Compute call -> POST callbackUrl with header <name>: <value>,
    body: taskType "asr", serviceId, audioFormat "wav", samplingRate, base64 audio.
    Text is in output[0].source (inside pipelineResponse[] for combined pipelines).

The browser converts the recording to 16 kHz mono WAV before sending.
Any failure raises; the frontend then falls back to typing. The app never breaks.
"""
import json
import time
import urllib.request

from . import config
from .errors import ServiceError

_cache: dict = {}  # language -> (expires_at, callback_url, key_name, key_value, service_id)
CACHE_SECONDS = 30 * 60


def _post(url: str, headers: dict, body: dict, timeout: int = 20) -> dict:
    req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json", **headers})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode())


def _pipeline(language: str):
    hit = _cache.get(language)
    if hit and hit[0] > time.time():
        return hit[1:]
    cfg = _post(
        config.BHASHINI_CONFIG_URL,
        {"userID": config.BHASHINI_USER_ID, "ulcaApiKey": config.BHASHINI_API_KEY},
        {
            "pipelineTasks": [{"taskType": "asr", "config": {"language": {"sourceLanguage": language}}}],
            "pipelineRequestConfig": {"pipelineId": config.BHASHINI_PIPELINE_ID},
        },
    )
    endpoint = cfg["pipelineInferenceAPIEndPoint"]
    service_id = cfg["pipelineResponseConfig"][0]["config"][0]["serviceId"]
    value = (time.time() + CACHE_SECONDS, endpoint["callbackUrl"],
             endpoint["inferenceApiKey"]["name"], endpoint["inferenceApiKey"]["value"], service_id)
    _cache[language] = value
    return value[1:]


def transcribe(audio_base64: str, language: str = "or", sampling_rate: int = 16000) -> str:
    if not config.bhashini_enabled():
        raise ServiceError(503, "Bhashini is not configured")
    try:
        callback_url, key_name, key_value, service_id = _pipeline(language)
        result = _post(callback_url, {key_name: key_value}, {
            "pipelineTasks": [{
                "taskType": "asr",
                "config": {
                    "language": {"sourceLanguage": language},
                    "serviceId": service_id,
                    "audioFormat": "wav",
                    "samplingRate": sampling_rate,
                },
            }],
            "inputData": {"audio": [{"audioContent": audio_base64}]},
        })
        task = result["pipelineResponse"][0] if "pipelineResponse" in result else result
        return task["output"][0]["source"]
    except ServiceError:
        raise
    except Exception as exc:
        _cache.pop(language, None)
        raise ServiceError(502, f"Bhashini ASR failed: {exc}") from exc
