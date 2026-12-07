from media_rerank_service import MediaAsset, RerankRequest, rerank_media


def test_rerank_returns_api_order_for_creator_delivery(monkeypatch):
    assets = [
        MediaAsset("a", "Concert", "Vertical live clip"),
        MediaAsset("b", "Studio", "Long walkthrough"),
    ]
    monkeypatch.setattr("media_rerank_service.embed", lambda text: [0.1, 0.2])
    monkeypatch.setattr(
        "media_rerank_service._post",
        lambda path, payload: {"data": [{"index": 1}, {"index": 0}]},
    )

    ordered = rerank_media(RerankRequest("mobile concert clip", assets, top_k=2))

    assert [asset.asset_id for asset in ordered] == ["b", "a"]
