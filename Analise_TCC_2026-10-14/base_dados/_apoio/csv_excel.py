"""Codificação dos CSVs para abertura no Excel, sem alterar seu conteúdo."""
from pathlib import Path
import codecs


def preparar_csvs_para_excel(raiz: Path) -> None:
    arquivos = [
        raiz / '04_Catalogo_de_temas.csv',
        raiz / '05_Matriz_de_cenarios.csv',
        raiz / 'estruturas_cadastro' / 'pessoas_grupos.estrutura.csv',
    ]
    for arquivo in arquivos:
        original = arquivo.read_bytes()
        # Leitura estrita evita mascarar caracteres inválidos por substituição.
        texto = original.decode('utf-8-sig', errors='strict')
        exportado = codecs.BOM_UTF8 + texto.encode('utf-8', errors='strict')
        if exportado != original:
            arquivo.write_bytes(exportado)


if __name__ == '__main__':
    preparar_csvs_para_excel(Path(__file__).resolve().parents[2])
