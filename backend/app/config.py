from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Configuracao(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/plataforma"
    horas_sessao: int = 12
    origens_cors: str = "http://localhost:5173,http://localhost:8080"
    conecta_url: str = ""
    conecta_token: str = ""
    redis_url: str = ""
    tarefas_na_api: bool = True
    ia_chave_criptografia: str = ""
    ia_openai_url: str = "https://api.openai.com/v1"
    ia_ollama_url: str = ""
    licenca_instalacao: str = ""
    licenca_chave_publica: str = ""
    sites_conhecimento: str = ""
    ia_embeddings_url: str = ""
    ia_embeddings_modelo: str = ""
    ia_embeddings_chave: str = ""
    meta_app_secret: str = ""
    meta_verify_token: str = ""
    meta_graph_versao: str = "v26.0"
    integracoes_origens: str = ""
    # código impresso pelo instalar.sh: sem ele ninguém faz a primeira configuração antes do dono
    codigo_instalacao: str = ""
    expor_docs: bool = False


@lru_cache
def configuracao() -> Configuracao:
    return Configuracao()
