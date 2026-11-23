import datetime

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import relationship

from .db import Base


class Setor(Base):
    __tablename__ = "setores"

    id = Column(Integer, primary_key=True)
    nome = Column(String(120), unique=True, nullable=False)

    funcionarios = relationship("Funcionario", back_populates="setor")


class Lider(Base):
    __tablename__ = "lideres"

    id = Column(Integer, primary_key=True)
    nome = Column(String(255), nullable=False)
    cpf = Column(String(11), unique=True, nullable=False, index=True)

    funcionarios = relationship("Funcionario", back_populates="lider")


class Funcionario(Base):
    __tablename__ = "funcionarios"

    id = Column(Integer, primary_key=True)
    nome = Column(String(255), nullable=False)
    setor_id = Column(Integer, ForeignKey("setores.id"), nullable=False)
    lider_id = Column(Integer, ForeignKey("lideres.id"), nullable=False)

    setor = relationship("Setor", back_populates="funcionarios")
    lider = relationship("Lider", back_populates="funcionarios")


class Voto(Base):
    __tablename__ = "votos"
    __table_args__ = (UniqueConstraint("lider_id", name="uq_voto_por_lider"),)

    id = Column(Integer, primary_key=True)
    lider_id = Column(Integer, ForeignKey("lideres.id"), nullable=False)
    funcionario_id = Column(Integer, ForeignKey("funcionarios.id"), nullable=False)
    criado_em = Column(DateTime, default=datetime.datetime.utcnow)

    lider = relationship("Lider")
    funcionario = relationship("Funcionario")


class Avaliacao(Base):
    __tablename__ = "avaliacoes"
    __table_args__ = (UniqueConstraint("lider_id", "funcionario_id", name="uq_avaliacao_lider_funcionario"),)

    id = Column(Integer, primary_key=True)
    lider_id = Column(Integer, ForeignKey("lideres.id"), nullable=False)
    funcionario_id = Column(Integer, ForeignKey("funcionarios.id"), nullable=False, index=True)
    nota_1 = Column(Integer, nullable=False)
    nota_2 = Column(Integer, nullable=False)
    nota_3 = Column(Integer, nullable=False)
    nota_4 = Column(Integer, nullable=False)
    nota_5 = Column(Integer, nullable=False)
    nota_6 = Column(Integer, nullable=False)
    nota_7 = Column(Integer, nullable=False)
    nota_8 = Column(Integer, nullable=False)
    nota_9 = Column(Integer, nullable=False)
    nota_10 = Column(Integer, nullable=False)
    pontos_fortes = Column(Text, nullable=True)
    pontos_desenvolver = Column(Text, nullable=True)
    reconhecimento = Column(Text, nullable=True)
    criado_em = Column(DateTime, default=datetime.datetime.utcnow)

    lider = relationship("Lider")
    funcionario = relationship("Funcionario")

    @property
    def notas(self):
        return [getattr(self, f"nota_{i}") for i in range(1, 11)]

    @property
    def media(self):
        return sum(self.notas) / 10
