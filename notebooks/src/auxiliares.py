"""Funções de leitura usadas em vários notebooks."""
import pandas as pd

from .config import R


def ler(nome, pasta=R):
    """Lê um CSV de relatorios\\ (separador ; e vírgula decimal, para abrir direto no Excel brasileiro)."""
    return pd.read_csv(pasta / nome, sep=";", decimal=",")
