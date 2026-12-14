"""Encaminhamento local. Nenhum adaptador possui acesso de rede."""

from abc import ABC, abstractmethod


class Adapter(ABC):
    @abstractmethod
    def prepare(self, record): ...


class Manual(Adapter):
    def prepare(self, record):
        fields = record["data"] | record["names"]
        return "\n".join(
            ["Protocolo SIM: " + record["id"]]
            + [f"{field}: {value}" for field, value in fields.items() if value]
            + [
                "Anexos para envio manual: "
                + ", ".join(f["name"] for f in record["files"])
            ]
        )


class Blocked(Adapter):
    def prepare(self, record):
        raise PermissionError("Integração não homologada")


adapters = {"Manual": Manual(), "Formulário": Blocked(), "API": Blocked()}
