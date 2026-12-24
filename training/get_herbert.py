"""Downloads HerBERT (by Allegro, CC BY 4.0, 654 MB) and saves it in a format that can't contain code.

    training/.venv/bin/python training/get_herbert.py

The original is a pickle file, which may run code when opened. So only plain tables of numbers are
accepted here: anything else in the file stops the program.
"""

import pickle
import types
import urllib.request
from pathlib import Path

import torch
from safetensors.torch import save_file

FOLDER = Path(__file__).parent / "models" / "herbert"
URL = "https://huggingface.co/allegro/herbert-base-cased/resolve/50e33e0567be0c0b313832314c586e3df0dc2297/"
ALLOWED = {("collections", "OrderedDict"), ("torch._utils", "_rebuild_tensor_v2"), ("torch._utils", "_rebuild_parameter"),
           ("torch", "FloatStorage"), ("torch", "LongStorage")}


class NumbersOnly(pickle.Unpickler):
    def find_class(self, module, name):
        if (module, name) not in ALLOWED:
            raise pickle.UnpicklingError(f"the file asks for {module}.{name}, which is not a table of numbers")
        return super().find_class(module, name)


def load(file, **options):
    return NumbersOnly(file, **options).load()


def main() -> None:
    FOLDER.mkdir(parents=True, exist_ok=True)
    for name in ("config.json", "merges.txt", "vocab.json", "special_tokens_map.json", "tokenizer_config.json", "pytorch_model.bin"):
        if not (FOLDER / name).exists():
            urllib.request.urlretrieve(URL + name, FOLDER / name)
    reader = types.SimpleNamespace(Unpickler=NumbersOnly, load=load, __name__="numbers_only")
    tables = torch.load(FOLDER / "pytorch_model.bin", map_location="cpu", pickle_module=reader, weights_only=False)
    # Only the reading part is needed, not the word-guessing heads used in the original training.
    tables = {name.removeprefix("bert."): table.clone().contiguous() for name, table in tables.items() if name.startswith("bert.")}
    save_file(tables, FOLDER / "model.safetensors", metadata={"format": "pt"})
    (FOLDER / "pytorch_model.bin").unlink()
    print(f"Saved {len(tables)} tables of numbers in {FOLDER}")


if __name__ == "__main__":
    main()
