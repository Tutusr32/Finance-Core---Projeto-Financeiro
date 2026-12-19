from typing import Any

from models.transacoes import Transacoes


def transacao_to_dict(transacao: Transacoes) -> dict[str, Any]:
    return {
        "id": transacao.id,
        "conta_id": transacao.conta_id,
        "type": transacao.tipo,
        "amount": transacao.valor,
        "category": transacao.categoria,
        "data": transacao.data.isoformat() if transacao.data else None,
    }
