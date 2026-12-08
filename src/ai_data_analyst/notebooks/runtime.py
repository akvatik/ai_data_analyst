from pathlib import Path

import nbformat

from .builder import save


def execute(path: Path, output: Path, kernel: str, timeout: int):
    if path.resolve() == output.resolve():
        raise ValueError("Укажите другой путь для результата исполнения")
    if timeout < 1:
        raise ValueError("Таймаут должен быть положительным")
    try:
        from nbclient import NotebookClient
        from jupyter_client.kernelspec import KernelSpecManager, NoSuchKernel
    except ImportError:
        return {"status": "runtime_unavailable"}
    try:
        KernelSpecManager().get_kernel_spec(kernel)
    except NoSuchKernel:
        return {"status": "kernel_unavailable", "kernel": kernel}
    nb = nbformat.read(path, as_version=4)
    nbformat.validate(nb)
    client = NotebookClient(nb, kernel_name=kernel, timeout=timeout, allow_errors=False,
                            force_raise_errors=True, skip_cells_with_tag="",
                            resources={"metadata": {"path": str(path.resolve().parent)}})
    try:
        client.execute()
    except Exception as exc:
        return {"status": "execution_failed", "detail": str(exc)}
    nbformat.validate(nb)
    if any(o.output_type == "error" for c in nb.cells if c.cell_type == "code" for o in c.outputs):
        return {"status": "execution_failed"}
    save(nb, output)
    return {"status": "executed", "path": str(output), "kernel": kernel}
