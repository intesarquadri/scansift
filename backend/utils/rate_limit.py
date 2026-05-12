"""Rate limiter — sliding window per IP, stdlib only."""
import time, threading
from collections import defaultdict
from functools import wraps
from flask import request, jsonify

_lock = threading.Lock()
_hits = defaultdict(list)

def _clean(ip, window):
    now = time.time()
    _hits[ip] = [t for t in _hits[ip] if now - t < window]

def rate_limit(max_calls: int, window_seconds: int = 60):
    def decorator(f):
        @wraps(f)
        def wrapped(*args, **kwargs):
            ip = request.headers.get("X-Forwarded-For", request.remote_addr or "unknown").split(",")[0].strip()
            with _lock:
                _clean(ip, window_seconds)
                if len(_hits[ip]) >= max_calls:
                    retry = int(window_seconds - (time.time() - _hits[ip][0])) + 1
                    resp  = jsonify({"error": "Too many requests", "retry_after_seconds": retry})
                    resp.status_code = 429
                    resp.headers["Retry-After"] = str(retry)
                    return resp
                _hits[ip].append(time.time())
            return f(*args, **kwargs)
        return wrapped
    return decorator
