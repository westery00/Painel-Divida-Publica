"""Identificadores das séries mensais do Banco Central."""
PERCENTUAIS = {
    "Setor Público Consolidado": 4513, "Governo Geral": 4536,
    "Governo Federal": 4504, "Banco Central": 4505, "Governos Estaduais": 4507,
    "Governos Municipais": 4508, "Empresas Estatais": 4509,
    "Empresas Estatais Federais": 4510, "Empresas Estatais Estaduais": 4511,
    "Empresas Estatais Municipais": 4512,
}
MONETARIAS = {nome: codigo - 35 for nome, codigo in PERCENTUAIS.items() if nome != "Governo Geral"}
