"""Tests for provider normalization, validation, and adapters."""

import io
import urllib.error
import urllib.request
from datetime import datetime, timezone
from decimal import Decimal

import pytest

from app.domain.assets.asset import Asset, AssetType
from app.domain.assets.mapping import SymbolMapping
from app.domain.ids import AssetId
from app.domain.market_data.bar import Adjustment, Bar, Timeframe
from app.domain.money import Currency, Money
from app.domain.quantity import Quantity
from app.infrastructure.providers import (
    ProviderError,
    ProviderRegistry,
    select_mapping,
)
from app.infrastructure.providers.alpaca import AlpacaProvider
from app.infrastructure.providers.coingecko import CoinGeckoProvider
from app.infrastructure.providers.http import PacedTransport, UrllibTransport, redact
from app.infrastructure.providers.normalize import PricePoint
from app.infrastructure.providers.request import SeriesRequest
from app.infrastructure.providers.twelvedata import TwelveDataProvider
from app.infrastructure.providers.validation import validate_series
from app.infrastructure.providers.yahoo import YFinanceProvider


class ScriptedTransport:
    def __init__(self, payloads: list[object]) -> None:
        self.payloads = list(payloads)
        self.urls: list[str] = []
        self.headers: list[dict[str, str]] = []

    def get_json(
        self,
        url: str,
        headers: dict[str, str],
        secrets: tuple[str, ...],
    ) -> object:
        self.urls.append(url)
        self.headers.append(dict(headers))
        if not self.payloads:
            raise ProviderError(url)
        return self.payloads.pop(0)


def _asset(symbol: str = "AAPL", asset_type: AssetType = AssetType.STOCK) -> Asset:
    currency = "USD" if symbol != "SIE" else "EUR"
    return Asset(
        asset_id=AssetId.parse(f"asset-{symbol.lower()}"),
        symbol=symbol,
        name=symbol,
        asset_type=asset_type,
        currency=Currency.parse(currency),
    )


def _mapping(
    asset: Asset,
    provider: str,
    timeframe: Timeframe = Timeframe.DAILY,
    priority: int = 1,
    provider_symbol: str | None = None,
    market: str | None = None,
) -> SymbolMapping:
    return SymbolMapping(
        asset_id=asset.asset_id,
        provider=provider,
        provider_symbol=provider_symbol or asset.symbol,
        timeframe=timeframe,
        priority=priority,
        market=market,
    )


def _bar(asset: Asset, day: int, source: str = "synthetic") -> Bar:
    return Bar(
        asset_id=asset.asset_id,
        timeframe=Timeframe.DAILY,
        timestamp=datetime(2024, 1, day, tzinfo=timezone.utc),
        open=Money.of("100", "USD"),
        high=Money.of("110", "USD"),
        low=Money.of("90", "USD"),
        close=Money.of("105", "USD"),
        volume=Quantity.of("1"),
        adjustment=Adjustment.RAW,
        source=source,
    )


def test_paced_transport_waits_between_calls() -> None:
    class _Inner:
        def get_json(
            self,
            url: str,
            headers: dict[str, str],
            secrets: tuple[str, ...],
        ) -> object:
            return {"ok": True}

    times = iter((0.0, 0.0, 0.0))
    slept: list[float] = []
    transport = PacedTransport(
        _Inner(),
        8.0,
        sleep=slept.append,
        monotonic=lambda: next(times),
    )
    transport.get_json("https://example.test/1", {}, ())
    transport.get_json("https://example.test/2", {}, ())

    assert slept == [8.0]


def test_redact_removes_secret_values() -> None:
    assert redact("key=test-key", ("test-key",)) == "key=[redacted]"


def test_validate_series_rejects_duplicate_timestamps() -> None:
    asset = _asset()
    with pytest.raises(ProviderError, match="strictly increasing"):
        validate_series((_bar(asset, 2), _bar(asset, 2)))


def test_transport_parses_decimals_and_retries_429(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = {"count": 0}

    class _Response:
        status = 200

        def read(self) -> bytes:
            return b'{"price": 100.5}'

        def __enter__(self) -> "_Response":
            return self

        def __exit__(self, *exc: object) -> None:
            return None

    def urlopen(request: urllib.request.Request, timeout: int) -> "_Response":
        calls["count"] += 1
        if calls["count"] == 1:
            raise urllib.error.HTTPError(
                request.full_url,
                429,
                "rate",
                hdrs=None,
                fp=io.BytesIO(b"slow test-key"),
            )
        return _Response()

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    slept: list[int] = []
    payload = UrllibTransport(sleep=slept.append).get_json(
        "https://example.test?apikey=test-key",
        {},
        ("test-key",),
    )

    assert calls["count"] == 2
    assert slept == [60]
    assert payload == {"price": Decimal("100.5")}


def test_twelvedata_pages_raw_utc_bars_and_redacts_keys() -> None:
    asset = _asset()
    mapping = _mapping(asset, "twelvedata", market="XNAS")
    transport = ScriptedTransport(
        [
            {
                "status": "ok",
                "values": [
                    _twelve("2024-01-03", "101"),
                    _twelve("2024-01-02", "100.50"),
                ],
            },
            {"status": "ok", "values": [_twelve("2024-01-01", "99")]},
        ]
    )
    bars = TwelveDataProvider(transport, api_key="test-key", page_size=2).fetch(
        SeriesRequest(asset, mapping)
    )

    assert [bar.timestamp.day for bar in bars] == [1, 2, 3]
    assert bars[1].close == Money.of("100.50", "USD")
    assert bars[1].adjustment is Adjustment.SPLIT
    assert bars[1].source == "twelvedata"
    assert bars[1].timestamp == datetime(2024, 1, 2, tzinfo=timezone.utc)
    assert "adjust=splits" in transport.urls[0]
    assert "timezone=UTC" in transport.urls[0]
    assert "outputsize=2" in transport.urls[0]
    assert "exchange=XNAS" in transport.urls[0]
    assert "end_date=2024-01-01T23%3A59%3A59" in transport.urls[1]
    failing = ScriptedTransport([{"status": "error", "message": "bad key test-key"}])
    with pytest.raises(ProviderError, match="redacted") as caught:
        TwelveDataProvider(failing, api_key="test-key").fetch(
            SeriesRequest(asset, mapping)
        )
    assert "test-key" not in str(caught.value)


def test_twelvedata_rejects_a_bar_without_volume_or_invalid_ohlc() -> None:
    asset = _asset()
    mapping = _mapping(asset, "twelvedata")
    missing = ScriptedTransport(
        [
            {
                "values": [
                    {
                        "datetime": "2024-01-02",
                        "open": "1",
                        "high": "1",
                        "low": "1",
                        "close": "1",
                    }
                ]
            }
        ]
    )
    crossed = ScriptedTransport(
        [{"values": [_twelve("2024-01-02", "105", high="100")]}]
    )
    with pytest.raises(ProviderError, match="no volume"):
        TwelveDataProvider(missing, api_key="test-key").fetch(
            SeriesRequest(asset, mapping)
        )
    with pytest.raises(ProviderError, match="high must cover"):
        TwelveDataProvider(crossed, api_key="test-key").fetch(
            SeriesRequest(asset, mapping)
        )


def test_alpaca_follows_the_page_token_for_raw_iex_bars() -> None:
    asset = _asset()
    mapping = _mapping(asset, "alpaca")
    transport = ScriptedTransport(
        [
            {
                "bars": [_alpaca("2024-01-02T00:00:00Z", "10")],
                "next_page_token": "page-2",
            },
            {"bars": [_alpaca("2024-01-03T00:00:00Z", "11")], "next_page_token": None},
        ]
    )
    bars = AlpacaProvider(
        transport, api_key_id="key-id", api_secret="key-secret"
    ).fetch(SeriesRequest(asset, mapping))

    assert [bar.close.amount for bar in bars] == [Decimal("10"), Decimal("11")]
    assert bars[0].adjustment is Adjustment.SPLIT
    assert bars[0].source == "alpaca"
    assert "adjustment=split" in transport.urls[0]
    assert "feed=iex" in transport.urls[0]
    assert "timeframe=1Day" in transport.urls[0]
    assert "page_token=page-2" in transport.urls[1]
    assert transport.headers[0]["APCA-API-KEY-ID"] == "key-id"
    assert transport.headers[0]["APCA-API-SECRET-KEY"] == "key-secret"


def test_alpaca_crypto_uses_the_crypto_endpoint() -> None:
    asset = _asset("BTC", AssetType.CRYPTO)
    mapping = _mapping(asset, "alpaca", Timeframe.H4, provider_symbol="BTC/USD")
    transport = ScriptedTransport(
        [
            {
                "bars": {"BTC/USD": [_alpaca("2024-01-02T00:00:00Z", "40000")]},
                "next_page_token": None,
            }
        ]
    )
    bars = AlpacaProvider(
        transport, api_key_id="key-id", api_secret="key-secret"
    ).fetch(SeriesRequest(asset, mapping))

    assert bars[0].timeframe is Timeframe.H4
    assert bars[0].adjustment is Adjustment.RAW
    assert "crypto/us/bars" in transport.urls[0]
    assert "symbols=BTC%2FUSD" in transport.urls[0]
    assert "adjustment=" not in transport.urls[0]
    assert "feed=" not in transport.urls[0]


def test_yfinance_daily_uses_injected_rows_and_refuses_4h() -> None:
    asset = _asset()
    calls = {"count": 0}

    def history(
        symbol: str, start: datetime | None, end: datetime | None
    ) -> tuple[PricePoint, ...]:
        calls["count"] += 1
        return (
            _point(3),
            _point(2),
        )

    provider = YFinanceProvider(history)
    bars = provider.fetch(SeriesRequest(asset, _mapping(asset, "yfinance")))
    with pytest.raises(ProviderError, match="no native 4h") as caught:
        provider.fetch(SeriesRequest(asset, _mapping(asset, "yfinance", Timeframe.H4)))

    assert calls["count"] == 1
    assert [bar.timestamp.day for bar in bars] == [2, 3]
    assert bars[0].adjustment is Adjustment.SPLIT
    assert bars[0].source == "yfinance"
    assert "history was not called" not in str(caught.value)


def test_coingecko_does_not_invent_ohlcv() -> None:
    asset = _asset("BTC", AssetType.CRYPTO)
    provider = CoinGeckoProvider()
    with pytest.raises(ProviderError, match="not OHLCV"):
        provider.fetch(SeriesRequest(asset, _mapping(asset, "coingecko")))
    with pytest.raises(ProviderError, match="does not include volume"):
        provider.fetch(SeriesRequest(asset, _mapping(asset, "coingecko", Timeframe.H4)))
    stock = _asset()
    with pytest.raises(ProviderError, match="limited to crypto"):
        provider.fetch(SeriesRequest(stock, _mapping(stock, "coingecko")))


def test_select_mapping_prefers_the_smaller_priority() -> None:
    asset = _asset()
    daily_late = _mapping(asset, "alpaca", priority=2)
    daily_first = _mapping(asset, "yfinance", priority=1)
    four_hour = _mapping(asset, "twelvedata", Timeframe.H4, priority=1)

    chosen = select_mapping((daily_late, four_hour, daily_first), Timeframe.DAILY)

    assert chosen == daily_first
    with pytest.raises(ProviderError, match="no symbol mapping"):
        select_mapping((four_hour,), Timeframe.DAILY)


def test_registry_rejects_an_unknown_provider_and_a_naive_window() -> None:
    asset = _asset()
    registry = ProviderRegistry((CoinGeckoProvider(),))
    with pytest.raises(ProviderError, match="not registered"):
        registry.fetch(asset, _mapping(asset, "twelvedata"))
    provider = YFinanceProvider(lambda symbol, start, end: ())
    with pytest.raises(ProviderError, match="timezone-aware"):
        provider.fetch(
            SeriesRequest(
                asset,
                _mapping(asset, "yfinance"),
                start=datetime(2024, 1, 1),
            )
        )


def _twelve(moment: str, close: str, high: str = "110") -> dict[str, str]:
    return {
        "datetime": moment,
        "open": "100",
        "high": high,
        "low": "90",
        "close": close,
        "volume": "10.5",
    }


def _alpaca(moment: str, close: str) -> dict[str, str]:
    return {"t": moment, "o": close, "h": close, "l": close, "c": close, "v": "5"}


def _point(day: int) -> PricePoint:
    return PricePoint(
        timestamp=datetime(2024, 1, day, tzinfo=timezone.utc),
        open=Decimal("100"),
        high=Decimal("110"),
        low=Decimal("90"),
        close=Decimal("105"),
        volume=Decimal("1"),
    )
