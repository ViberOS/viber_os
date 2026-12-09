import math


class Vibegotchi:
    def __init__(self, nome):
        self.nome = nome
        self.fome = 50
        self.energia = 100
        self.humor = 100
        self.doente = False
        self.vezes_alimentado = 0

    @property
    def saciedade(self):
        return 100 - self.fome

    @property
    def cuidados(self):
        return self.saciedade, self.energia, self.humor

    @property
    def cuidados_perfeitos(self):
        return self.cuidados == (100, 100, 100)

    def alimentar(self):
        self.fome -= 10
        self.energia += 5
        self.humor += 5
        self.vezes_alimentado += 1
        self.limitar_valores()

    def brincar(self):
        self.fome += 5
        self.energia -= 10
        self.humor += 15
        self.limitar_valores()

    def dormir(self):
        self.fome += 5
        self.energia += 20
        self.humor += 10
        self.limitar_valores()

    def acariciar(self):
        self.humor += 10
        self.limitar_valores()

    def medicar(self):
        if not self.doente or not all(self.cuidados):
            return False
        self.doente = False
        return True

    def limitar_valores(self):
        self.fome = max(0, min(self.fome, 100))
        self.energia = max(0, min(self.energia, 100))
        self.humor = max(0, min(self.humor, 100))
        if not any(self.cuidados):
            self.doente = True

    def passar_tempo(self):
        self.fome += 5
        self.energia -= 5
        self.humor -= 5
        self.limitar_valores()

    def expressao(self, reacao=None):
        if self.doente:
            return "sick"
        if reacao:
            return reacao
        if self.energia <= 25:
            return "sleepy"
        if self.saciedade <= 25:
            return "angry"
        if self.humor <= 35:
            return "sad"
        if self.cuidados_perfeitos:
            return "happy"
        return "idle"

    def para_dict(self):
        return {
            "nome": self.nome,
            "fome": self.fome,
            "energia": self.energia,
            "humor": self.humor,
            "doente": self.doente,
            "vezes_alimentado": self.vezes_alimentado,
        }

    @classmethod
    def de_dict(cls, dados):
        nome = dados["nome"]
        if not isinstance(nome, str) or not nome.strip():
            raise ValueError("Nome inválido")
        pet = cls(nome)
        for campo in ("fome", "energia", "humor"):
            valor = dados[campo]
            if isinstance(valor, bool) or not isinstance(valor, (int, float)) or not math.isfinite(valor):
                raise ValueError(f"{campo} inválido")
            setattr(pet, campo, valor)
        alimentado = dados.get("vezes_alimentado", 0)
        if isinstance(alimentado, bool) or not isinstance(alimentado, int):
            raise ValueError("Contador inválido")
        pet.vezes_alimentado = max(0, alimentado)
        pet.doente = dados.get("doente") is True
        pet.limitar_valores()
        return pet