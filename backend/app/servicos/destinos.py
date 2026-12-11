import httpx


def endereco_autorizado(endereco: str, origens: str) -> httpx.URL:
    """Valida a origem final depois de expandir variáveis."""
    def origem(url: httpx.URL) -> tuple[str, str, int | None]:
        return url.scheme, url.host, url.port

    try:
        url = httpx.URL(endereco)
        permitidos = {origem(httpx.URL(item.strip())) for item in origens.split(",") if item.strip()}
    except httpx.InvalidURL as erro:
        raise httpx.RequestError("Endereço de integração inválido") from erro
    if url.scheme not in {"http", "https"} or not url.host or url.userinfo or url.fragment:
        raise httpx.RequestError("Endereço de integração inválido")
    if origem(url) not in permitidos:
        raise httpx.RequestError("Origem de integração não autorizada")
    return url
