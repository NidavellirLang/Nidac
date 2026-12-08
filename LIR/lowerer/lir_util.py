from ..lirs import Alloca, Load


def materialize(block_manager, id_alloc, value):
    """Emit a Load for an Alloca value into the current block."""
    if not isinstance(value, Alloca):
        return value

    load = Load(pointer=value, type=value.type, id=id_alloc.alloc())
    block_manager.add_instruction(load)

    return load
