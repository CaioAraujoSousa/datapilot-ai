import sys

from src.loader import carregar_arquivo, listar_abas
from src.profiler import perfilar

caminho = sys.argv[1]
aba = sys.argv[2] if len(sys.argv) > 2 else None

with open(caminho, "rb") as arquivo:
    if caminho.lower().endswith((".xlsx", ".xlsm")):
        print("Abas:", ", ".join(listar_abas(arquivo)))
    df = carregar_arquivo(arquivo, caminho, aba=aba)

if df.attrs:
    print(f"Aba usada: {df.attrs['aba']} | cabeçalho na linha {df.attrs['linha_cabecalho']}")

_, perfil = perfilar(df)
print(f"{perfil.linhas} linhas, {perfil.linhas_duplicadas} duplicadas\n")
for c in perfil.colunas:
    print(f"{c.nome:28} {c.tipo:14} nulos={c.nulos:<5} únicos={c.unicos:<6} inválidos={c.invalidos}")