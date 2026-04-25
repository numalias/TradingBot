import hashlib
import hmac
import json
import time
import uuid
import requests

BASE_URL = "https://api.coinbase.com"


class CoinbaseClient:
    def __init__(self, api_key: str, api_secret: str):
        self.api_key = api_key
        self.api_secret = api_secret

    def _headers(self, method: str, path: str, body: str = "") -> dict:
        timestamp = str(int(time.time()))
        message = timestamp + method.upper() + path + body
        signature = hmac.new(
            self.api_secret.encode("utf-8"),
            message.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        return {
            "CB-ACCESS-KEY": self.api_key,
            "CB-ACCESS-SIGN": signature,
            "CB-ACCESS-TIMESTAMP": timestamp,
            "Content-Type": "application/json",
        }

    def get_usd_balance(self) -> float:
        path = "/api/v3/brokerage/accounts"
        resp = requests.get(
            BASE_URL + path,
            headers=self._headers("GET", path),
        )
        resp.raise_for_status()
        for account in resp.json().get("accounts", []):
            if account.get("currency") == "USD":
                return float(account["available_balance"]["value"])
        return 0.0

    def place_market_order(self, side: str, product_id: str, size_usd: float) -> str:
        path = "/api/v3/brokerage/orders"
        body = json.dumps({
            "client_order_id": str(uuid.uuid4()),
            "product_id": product_id,
            "side": side,
            "order_configuration": {
                "market_market_ioc": {"quote_size": str(round(size_usd, 2))}
            },
        })
        # body must be sent as raw string (data=) because the HMAC signature was
        # computed over the same serialized string — using json= would re-serialize
        # and break the signature.
        resp = requests.post(
            BASE_URL + path,
            headers=self._headers("POST", path, body),
            data=body,
        )
        resp.raise_for_status()
        data = resp.json()
        if not data.get("success"):
            error = data.get("error_response", {})
            raise RuntimeError(f"Order rejected: {error.get('message', 'unknown')}")
        return data["success_response"]["order_id"]

    def cancel_order(self, order_id: str) -> bool:
        path = "/api/v3/brokerage/orders/batch_cancel"
        body = json.dumps({"order_ids": [order_id]})
        resp = requests.post(
            BASE_URL + path,
            headers=self._headers("POST", path, body),
            data=body,
        )
        resp.raise_for_status()
        results = resp.json().get("results", [])
        return any(r.get("success") for r in results)

    def get_btc_price(self) -> float:
        path = "/api/v3/brokerage/best_bid_ask?product_ids=BTC-USD"
        resp = requests.get(BASE_URL + path, headers=self._headers("GET", path))
        resp.raise_for_status()
        pricebooks = resp.json().get("pricebooks", [])
        if not pricebooks or not pricebooks[0].get("asks"):
            raise ValueError("No ask prices available for BTC-USD")
        return float(pricebooks[0]["asks"][0]["price"])
