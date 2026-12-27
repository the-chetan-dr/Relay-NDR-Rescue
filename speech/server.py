"""Optional private CPU worker. Run separately from Vercel."""

import os, hmac, io
from fastapi import FastAPI, Request, HTTPException
from faster_whisper import WhisperModel
from starlette.concurrency import run_in_threadpool

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
model = WhisperModel(
    os.getenv("WHISPER_MODEL", "small"),
    device="cpu",
    compute_type="int8",
    cpu_threads=4,
)


def decode(raw):
    import av, numpy as np

    # Decode a bounded duration, with no filesystem or network input protocols.
    pcm = []
    with av.open(io.BytesIO(raw), options={"protocol_whitelist": "pipe"}) as f:
        resampler = av.AudioResampler(format="s16", layout="mono", rate=16000)
        for frame in f.decode(audio=0):
            for sample in resampler.resample(frame):
                pcm.append(sample.to_ndarray().flatten())
                if sum(map(len, pcm)) > 16000 * 32:
                    raise ValueError()
    if not pcm:
        return ""
    parts, _ = model.transcribe(
        np.concatenate(pcm).astype("float32") / 32768, beam_size=2, vad_filter=True
    )
    return " ".join(s.text.strip() for s in parts)


@app.post("/transcribe")
async def transcribe(request: Request):
    key = os.getenv("SPEECH_TOKEN")
    if not key or not hmac.compare_digest(
        "Bearer " + key, request.headers.get("authorization", "")
    ):
        raise HTTPException(403)
    if not 0 < int(request.headers.get("content-length", "0")) <= 3000000:
        raise HTTPException(413)
    try:
        return {"text": await run_in_threadpool(decode, await request.body())}
    except Exception:
        raise HTTPException(422, "Unreadable audio")
