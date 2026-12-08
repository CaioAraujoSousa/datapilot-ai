from datetime import datetime

from openpyxl import Workbook

wb = Workbook()

capa = wb.active
capa.title = "Capa"
capa["B2"] = "Controle de estoque - Loja Centro"

estoque = wb.create_sheet("Estoque")
estoque["B1"] = "Relatório de estoque"
estoque["B2"] = "Gerado em 03/12/2026"
estoque.append([])
estoque.append([None, "Item", "Categoria", "Entrada", "Estoque", "Custo_Unit", "Ativo"])
itens = [
    ("Parafuso", "Fixação", 120, 0.35), ("Porca", "Fixação", 300, 0.20),
    ("Arruela", "Fixação", 80, 0.10), ("Furadeira", "Ferramentas", 6, 289.90),
    ("Martelo", "Ferramentas", 14, 39.50), ("Serra", "Ferramentas", 9, 64.00),
    ("Tinta Branca", "Pintura", 25, 119.90), ("Pincel", "Pintura", 60, 8.75),
    ("Rolo", "Pintura", 33, 15.00), ("Fita Isolante", "Elétrica", 150, 4.50),
    ("Lâmpada LED", "Elétrica", 210, 9.90), ("Cabo 2,5mm", "Elétrica", 40, 189.00),
]
for i, (item, categoria, qtd, custo) in enumerate(itens):
    estoque.append([None, item, categoria, datetime(2026, 10, 1 + i * 2), qtd, custo, i % 5 != 0])

metas = wb.create_sheet("Metas")
metas.append(["Mês", "Meta"])
for mes, meta in [("Out", 5000), ("Nov", 5500), ("Dez", 7000)]:
    metas.append([mes, meta])

wb.save("data/exemplo_estoque.xlsx")
print("Criado: data/exemplo_estoque.xlsx")