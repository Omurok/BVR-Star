# 第三方聲明

- Swiss Ephemeris / pyswisseph：Astrodienst AG；AGPL 或專業授權雙軌。此專案及公開服務採 AGPL-3.0-or-later。閉源或不符合 AGPL 的使用者須自行向 Astrodienst 取得適用授權。
- Swiss Ephemeris data files：`sepl_18.se1`、`semo_18.se1`，由官方 Swiss Ephemeris GitHub 鏡像的**不可變 commit** `cae9ecd4b201544d85e411aced17660932514d43` 下載，並以固定 SHA-256 驗證（不得改指向 `master`：上游於 2026-11-21 重寫了 `sepl_18.se1`，導致舊鎖定值失配；升級星曆須審核新 commit 並同步更新 `scripts/fetch_ephemeris.py` 的 commit 與雜湊）。
- OpenStreetMap Nominatim：地址解析結果受 OpenStreetMap attribution 與 ODbL 條款約束；公開供應商只供低流量解析。
- IANA Time Zone Database / Python `tzdata`：歷史民用時區資料。
- FastAPI、Pydantic、Uvicorn、Typer、geopy、timezonefinder：各自依其上游開源授權使用。

上游專案及版本以 `pyproject.toml` 與 `uv.lock` 為準。
