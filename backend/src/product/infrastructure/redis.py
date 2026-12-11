from redis.asyncio import Redis


def create_redis_client(redis_url: str) -> Redis:
    """Cria um cliente Redis assíncrono a partir de uma URL de conexão.

    decode_responses=True converte respostas de bytes para str automaticamente
    (por exemplo, retornando 'PONG' em vez de b'PONG').
    """
    return Redis.from_url(redis_url, decode_responses=True)


async def ping_redis(client: Redis) -> bool:
    """Verifica se o servidor Redis está acessível respondendo ao comando PING.

    Retorna:
        True se o Redis responder positivamente ao PING; False caso contrário.
    """
    result = await client.ping()
    return bool(result)


async def close_redis_client(client: Redis) -> None:
    """Encerra o cliente Redis assíncrono e libera seu pool interno de conexões."""
    await client.aclose()
