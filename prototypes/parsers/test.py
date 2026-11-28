
import json
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from prototypes.parsers.parse import Parser

if __name__ == "__main__":
    texto = " ".join(sys.argv[1:]) or (
        "Comprei o fone na Black Friday. O som é incrível e a bateria dura o dia todo, "
        "mas a entrega atrasou uma semana e o suporte nunca respondeu meu e-mail. "
        "Se acontecer de novo, não compro mais com vocês."
    )
    print(json.dumps(Parser().parse(texto).model_dump(), ensure_ascii=False, indent=2))