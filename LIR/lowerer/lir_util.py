from ..lirs import AllocaLIR, LoadLIR


def materialize(block_manager, id_alloc, value):
    """Emit a LoadLIR for an AllocaLIR value into the current block."""
    if not isinstance(value, AllocaLIR):
        return value

    load = LoadLIR(pointer=value, type=value.type, id=id_alloc.alloc())
    block_manager.add_instruction(load)

    return load
