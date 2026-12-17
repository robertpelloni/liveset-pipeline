#!/usr/bin/env python3
"""Fingerprint probe windows with Shazam (shazamio) through the egress proxy.
The VM's direct outbound TLS is intercepted; aiohttp must trust_env to use
HTTPS_PROXY. shazamio's default client doesn't, so inject a proxied one."""
import asyncio, json, sys, glob, os
from shazamio import Shazam
from shazamio.client import HTTPClient

PROXY = os.environ.get("https_proxy") or os.environ.get("HTTPS_PROXY")

class ProxiedHTTPClient(HTTPClient):
    async def request(self, method, url, **kwargs):
        kwargs["proxy"] = PROXY
        return await super().request(method, url, **kwargs)
    async def request_text(self, url, *args, **kwargs):
        kwargs["proxy"] = PROXY
        return await super().request_text(url, *args, **kwargs)

async def main():
    sh = Shazam(http_client=ProxiedHTTPClient())
    for path in sorted(glob.glob(sys.argv[1])):
        try:
            out = await sh.recognize(path)
            tr = out.get("track") or {}
            album = None
            if tr:
                for sec in tr.get("sections") or []:
                    for md in sec.get("metadata") or []:
                        if md.get("title") == "Album":
                            album = md.get("text")
            print(json.dumps({
                "probe": path.split("/")[-1],
                "match": bool(tr),
                "title": tr.get("title"),
                "artist": tr.get("subtitle"),
                "album": album,
            }), flush=True)
        except Exception as e:
            print(json.dumps({"probe": path.split("/")[-1], "match": False, "error": str(e)[:200]}), flush=True)

asyncio.run(main())
