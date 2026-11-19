"""A stand-in for PyTorch, only so that place.py, place3.py and arrows.py can be imported in the browser (Pyodide has no
PyTorch). Those files define their training classes on torch at import time (class Placer(nn.Module), @torch.no_grad(),
torch.utils.data.Dataset); this makes those lines load and nothing more. Generation never touches torch: it asks for
its networks through src/nets.py, which the browser answers with ONNX Runtime. Import it before anything else.

  python src/torch_stub.py      self-check: the generator imports and runs its numpy parts with this stand-in as torch
"""
import sys, types


def _attr(name):
    if name.startswith("__"):                   # let Python's own machinery see a plain object (no __path__, __wrapped__ ...)
        raise AttributeError(name)
    return _Any


class _Meta(type):
    __getattr__ = staticmethod(_attr)           # nn.Module, torch.utils.data.Dataset: attributes of a class


class _Any(metaclass=_Meta):
    """Every torch name: a base class, a value, or a decorator factory (torch.no_grad()(f) is f)."""
    def __init__(self, *a, **k):
        pass
    __getattr__ = staticmethod(_attr)

    def __call__(self, *a, **k):
        return a[0] if len(a) == 1 and callable(a[0]) and not k else _Any()


for _name in ("torch", "torch.nn", "torch.nn.functional", "torch.utils", "torch.utils.data"):
    if _name not in sys.modules:
        sys.modules[_name] = _m = types.ModuleType(_name)
        _m.__getattr__ = _attr

if __name__ == "__main__":
    import pathlib
    sys.path.insert(0, str(pathlib.Path(__file__).parent))
    import numpy as np, generate, place, arrows, torch
    assert torch.__getattr__ is _attr, "the real PyTorch was already loaded"
    f = lambda: 1
    assert torch.no_grad()(f) is f and issubclass(place.Placer, _Any) and arrows.TOK_PANELS.sum() > 0
    assert generate.pick(np.array([.9, .1]), np.array([True, False]), 1, 0).tolist() == [0]
    print("torch_stub.py self-check passed")
