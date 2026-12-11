#!/usr/bin/env python3
"""Fetch a 24-hour historical weather design-day profile from Open-Meteo ERA5.

Example:
  python scripts/weather_fetch.py --lat 24.7136 --lon 46.6753 --date 2025-08-15 --timezone Asia/Riyadh -o weather_profile.json
The returned profile is a historical reanalysis day, NOT an ASHRAE/NOAA percentile design condition.
"""
import argparse, json, urllib.parse, urllib.request
from datetime import datetime

API = "https://archive-api.open-meteo.com/v1/archive"
VARIABLES = [
    "temperature_2m", "relative_humidity_2m", "dew_point_2m",
    "direct_normal_irradiance", "diffuse_radiation", "shortwave_radiation"
]

def fetch(lat, lon, day, timezone="auto", timeout=45):
    datetime.strptime(day, "%Y-%m-%d")
    params = {
        "latitude": lat, "longitude": lon, "start_date": day, "end_date": day,
        "hourly": ",".join(VARIABLES), "timezone": timezone, "models": "era5",
        "temperature_unit": "celsius", "wind_speed_unit": "ms"
    }
    url = API + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": "SUNAH-Weather/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as response:
        data = json.loads(response.read().decode("utf-8"))
    hourly = data.get("hourly", {})
    times = hourly.get("time", [])
    if len(times) != 24:
        raise ValueError(f"Expected 24 local hourly records, received {len(times)}")
    def series(name):
        values = hourly.get(name)
        if not isinstance(values, list) or len(values) != 24 or any(v is None for v in values):
            raise ValueError(f"Open-Meteo did not return a complete 24-hour {name} series")
        return [float(v) for v in values]
    temp = series("temperature_2m")
    rh = series("relative_humidity_2m")
    dew = series("dew_point_2m")
    dni = series("direct_normal_irradiance")
    dhi = series("diffuse_radiation")
    ghi = series("shortwave_radiation")
    if any(x < 0 for x in dni + dhi + ghi):
        raise ValueError("Solar irradiance cannot be negative")
    return {
        "weather_source": {
            "provider": "Open-Meteo Historical Weather API",
            "dataset": "ERA5 hourly reanalysis",
            "api_url": url, "timezone": data.get("timezone", timezone),
            "requested_latitude": lat, "requested_longitude": lon, "grid_latitude": data.get("latitude"), "grid_longitude": data.get("longitude"), "elevation_m": data.get("elevation"),
            "date": day, "hourly_resolution": "1 hour",
            "retrieved_at_utc": datetime.utcnow().isoformat(timespec="seconds") + "Z",
            "classification": "Weather-Based historical reanalysis; not measured station data and not ASHRAE percentile design weather",
            "engine_use": "Hourly dry-bulb temperature and beam-normal/diffuse solar irradiance are consumed by RTS. Relative humidity and dew point are retained as source data but do not replace the separately specified outdoor ventilation design condition.",
            "units": {"temperature_2m":"degC","relative_humidity_2m":"%","dew_point_2m":"degC","direct_normal_irradiance":"W/m2","diffuse_radiation":"W/m2","shortwave_radiation":"W/m2"}
        },
        "hourly": {
            "time": times, "dry_bulb_c": temp, "relative_humidity_pct": rh,
            "dew_point_c": dew, "beam_normal_w_m2": dni,
            "diffuse_horizontal_w_m2": dhi, "global_horizontal_w_m2": ghi
        }
    }

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--lat",type=float,required=True); p.add_argument("--lon",type=float,required=True)
    p.add_argument("--date",required=True); p.add_argument("--timezone",default="auto")
    p.add_argument("-o","--output",default="weather_profile.json")
    a=p.parse_args()
    result=fetch(a.lat,a.lon,a.date,a.timezone)
    with open(a.output,"w",encoding="utf-8") as f: json.dump(result,f,ensure_ascii=False,indent=2)
    print(json.dumps({"output":a.output,"source":result["weather_source"],"hours":len(result["hourly"]["time"])},ensure_ascii=False,indent=2))

if __name__=="__main__": main()
