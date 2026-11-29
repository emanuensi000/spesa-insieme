"""Distingue un controllo rinviato dalla riuscita e dagli errori reali."""
import os
from pathlib import Path
from flyer_download import download_flyers
from offers import ProviderVerificationRequired


def append_env(name, message):
    if os.environ.get(name):
        with Path(os.environ[name]).open('a', encoding='utf-8') as file:
            file.write(message + '\n')


def main():
    try:
        download_flyers(Path('.cache/flyers-casal-bertone'))
    except ProviderVerificationRequired as error:
        print(f'::warning::{error}')
        append_env('GITHUB_OUTPUT', 'downloaded=false')
        append_env('GITHUB_STEP_SUMMARY', '### Controllo rinviato: verifica richiesta da Ipertriscount\nNessun nuovo volantino scaricato. Catalogo pubblicato conservato; il controllo ripartirà alla prossima esecuzione pianificata. Nessuna verifica umana viene aggirata.')
        return
    append_env('GITHUB_OUTPUT', 'downloaded=true')
    append_env('GITHUB_STEP_SUMMARY', '### Scaricamento completato\nArchivio della sede Casal Bertone disponibile negli artefatti. Pages verificherà il catalogo prima della pubblicazione.')


if __name__ == '__main__':
    main()
