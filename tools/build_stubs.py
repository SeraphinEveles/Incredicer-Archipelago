"""Assembly source of the code that incredicer/game.py adds to the running game.

Needs `pip install keystone-engine`. Running it assembles everything and compares it with the bytes in game.py.
FIRST_NODE, TEXTS, MAILBOX and STATE are 64-bit addresses that the client fills in when it patches the game.
"""
import importlib
import pathlib
import struct
import sys
import types

from keystone import KS_ARCH_X86, KS_MODE_64, Ks

PLACEHOLDERS = {"FIRST_NODE": 0x1111111111111111, "MAILBOX": 0x1111111111111111,
                "TEXTS": 0x2222222222222222, "STATE": 0x2222222222222222}

# Finds the text slot of a node (rax + rcx). rbx = node. The last word of a slot picks the color.
SLOT = """
mov rax, rbx
movabs rcx, FIRST_NODE
sub rax, rcx
xor edx, edx
mov ecx, 0x28
div rcx
shl rax, 9
movabs rcx, TEXTS
"""

# In place of "load the blue part of the node color". edx = 1 if the node is too expensive.
COLOR = """
movss xmm8, dword ptr [rip + {value}]
mov r11, rdx
""" + SLOT + """
movzx eax, word ptr [rax + rcx + 510]
test eax, eax
je end
dec eax
shl eax, 5
shl r11, 4
add r11, rax
lea rax, [rip + colors]
add rax, r11
movss xmm9, dword ptr [rax]
movss xmm10, dword ptr [rax + 4]
movss xmm8, dword ptr [rax + 8]
end:
ret
colors:
"""

# In place of "load the color of the dark film over unbought nodes".
FILM = """
xorps xmm0, xmm0
""" + SLOT + """
cmp word ptr [rax + rcx + 510], 0
jne end
movaps xmm0, xmmword ptr [rip + {value}]
end:
ret
"""

# In place of the call to the camera routine, once per frame. xmm6 = current time.
GRANT = """
push rbx
push rsi
sub rsp, 0x38
movabs rbx, MAILBOX
xor esi, esi
again:
cmp dword ptr [rbx + rsi*4], 0
je next
mov qword ptr [rbx + 0x28], 0
mov dword ptr [rbx + 0x34], 0
mov dword ptr [rbx + 0x38], 1
lea rcx, [rbx + 0x20]
movabs rax, STATE
cmp esi, 7
je hand
cmp dword ptr [rax + 0x2d3e8], 600
jae next
mov edx, esi
mov r8, qword ptr [rbx + rsi*8 + 0x40]
movaps xmm3, xmm6
call {buy_die}
jmp done
hand:
cmp dword ptr [rax + 0x2f32c], 150
jae next
mov rdx, qword ptr [rbx + 0x78]
movaps xmm2, xmm6
call {buy_hand}
done:
dec dword ptr [rbx + rsi*4]
next:
inc esi
cmp esi, 8
jb again
add rsp, 0x38
pop rsi
pop rbx
jmp {camera}
"""


def assemble(source: str, address: int) -> tuple[bytes, ...]:
    """The code, split where the two addresses go."""
    for name, value in PLACEHOLDERS.items():
        source = source.replace(name, hex(value))
    code = bytes(Ks(KS_ARCH_X86, KS_MODE_64).asm(source, address)[0])
    first, rest = code.split(struct.pack("<Q", 0x1111111111111111))
    return first, *rest.split(struct.pack("<Q", 0x2222222222222222))


def load_game_module():
    """game.py without the rest of the world, so that Archipelago is not needed."""
    folder = pathlib.Path(__file__).resolve().parent.parent / "incredicer"
    package = types.ModuleType("incredicer")
    package.__path__ = [str(folder)]
    sys.modules["incredicer"] = package
    return importlib.import_module("incredicer.game")


def main() -> int:
    game = load_game_module()
    film_end = len(b"".join(game.FILM_STUB)) + 16 - 1       # the load is followed by a 1 byte ret
    stubs = {
        "COLOR_STUB": assemble(COLOR.format(value=game.COLOR_VALUE - game.COLOR_CAVE - 9), game.COLOR_CAVE),
        "FILM_STUB": assemble(FILM.format(value=game.FILM_COLOR - game.FILM_CAVE - film_end), game.FILM_CAVE),
        "GRANT_STUB": assemble(GRANT.format(buy_die=game.BUY_DIE, buy_hand=game.BUY_HAND, camera=game.CAMERA),
                               game.GRANT_CAVE),
    }
    failed = 0
    for name, parts in stubs.items():
        same = parts == getattr(game, name)
        failed += not same
        print(f"{name}: {'matches game.py' if same else 'DIFFERENT from game.py'}")
        if not same:
            for part in parts:
                print("   ", part.hex().upper())
    return failed


if __name__ == "__main__":
    raise SystemExit(main())
