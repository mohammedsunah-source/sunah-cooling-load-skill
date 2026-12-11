#!/usr/bin/env python3
"""Offline regression tests for the Open-Meteo ERA5 weather fetcher."""
import io, json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import weather_fetch

class FakeResponse:
    def __init__(self, payload): self.payload = payload
    def __enter__(self): return self
    def __exit__(self, *args): return False
    def read(self): return json.dumps(self.payload).encode()

def payload():
    names = weather_fetch.VARIABLES
    hourly = {"time": [f"2025-08-15T{i:02d}:00" for i in range(24)]}
    for n in names: hourly[n] = [float(i + 1) for i in range(24)]
    return {"timezone":"Asia/Riyadh","latitude":24.75,"longitude":46.75,"elevation":612,"generationtime_ms":1.2,"hourly":hourly}

def main():
    old = weather_fetch.urllib.request.urlopen
    try:
        weather_fetch.urllib.request.urlopen = lambda *a, **k: FakeResponse(payload())
        result = weather_fetch.fetch(24.7136,46.6753,"2025-08-15","Asia/Riyadh")
        assert len(result["hourly"]["dry_bulb_c"]) == 24
        assert result["hourly"]["dry_bulb_c"][0] == 1.0
        assert result["hourly"]["beam_normal_w_m2"][-1] == 24.0
        assert result["weather_source"]["dataset"] == "ERA5 hourly reanalysis"
        assert result["weather_source"]["requested_latitude"] == 24.7136
        assert result["weather_source"]["grid_latitude"] == 24.75
        assert result["weather_source"]["grid_longitude"] == 46.75
        assert "not ASHRAE percentile" in result["weather_source"]["classification"]
        bad = payload(); bad["hourly"]["direct_normal_irradiance"][3] = None
        weather_fetch.urllib.request.urlopen = lambda *a, **k: FakeResponse(bad)
        try: weather_fetch.fetch(24.7136,46.6753,"2025-08-15","Asia/Riyadh")
        except ValueError: pass
        else: raise AssertionError("Incomplete weather series must fail closed")
    finally:
        weather_fetch.urllib.request.urlopen = old
    print("PASS: ERA5 weather profile parsing, source tagging, 24-hour validation, fail-closed behaviour")

if __name__ == "__main__": main()
