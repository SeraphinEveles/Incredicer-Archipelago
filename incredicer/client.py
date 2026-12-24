"""The Incredicer client: starts the game in its own save folder for each slot and keeps it in step with the server."""
import asyncio
import os
import shutil
import subprocess
import sys
import time

import Utils
from CommonClient import ClientCommandProcessor, CommonContext, get_base_parser, gui_enabled, logger, server_loop
from NetUtils import ClientStatus

from .data import GAME, SHOP_OPENERS
from .game import Game, GameError, Notes, new_save
from .session import Session

POLL_SECONDS = 0.25
ITEM_LIST_WAIT = 1.0     # the server sends your items right after the connection, but only if there are any


class IncredicerCommands(ClientCommandProcessor):
    ctx: "IncredicerContext"

    def _cmd_play(self) -> None:
        """Start Incredicer for the slot you are connected to."""
        self.ctx.start_game()

    def _cmd_progress(self) -> None:
        """Show how much of the skill tree you have bought."""
        session, snapshot = self.ctx.session, self.ctx.last_snapshot
        if not session or not snapshot:
            self.output("The game is not running.")
            return
        bought, total = session.tree_progress(snapshot)
        self.output(f"Skill tree: {bought} of {total} ({100 * bought // total}%).")


class IncredicerContext(CommonContext):
    game = GAME
    command_processor = IncredicerCommands
    items_handling = 0b111

    def __init__(self, server_address: str | None, password: str | None) -> None:
        super().__init__(server_address, password)
        self.slot_data: dict = {}
        self.session: Session | None = None
        self.last_snapshot = None
        self.memory = None
        self.wants_launch = False
        self.warned_platform = False
        self.connected_at = 0.0
        self.known_items: list[int] = []
        self.foreign: set[int] = set()

    async def server_auth(self, password_requested: bool = False) -> None:
        if password_requested and not self.password:
            await super().server_auth(password_requested)
        await self.get_username()
        await self.send_connect()

    def on_package(self, cmd: str, args: dict) -> None:
        if cmd == "Connected":
            self.drop_game()
            self.slot_data = args["slot_data"]
            self.finished_game = False
            self.known_items = []
            self.connected_at = time.monotonic()
            if self.slot_data.get("version") != 4:
                logger.error("This room was generated with a different version of the Incredicer apworld.")
                self.slot_data = {}
                return
            self.wants_launch = True
            Utils.async_start(self.send_msgs([{"cmd": "LocationScouts", "create_as_hint": 0,
                                               "locations": sorted(self.server_locations)}]))

    async def disconnect(self, allow_autoreconnect: bool = False) -> None:
        if not allow_autoreconnect:
            self.drop_game()
            self.slot_data = {}
        await super().disconnect(allow_autoreconnect)

    def make_gui(self) -> type:
        ui = super().make_gui()
        ui.base_title = "Archipelago Incredicer Client"
        return ui

    # ---- tooltips ----
    def describe(self, location: int) -> tuple[str, bool]:
        """What a location holds, and whether that opens a shop."""
        info = self.locations_info.get(location)
        if info is None:
            return "", False
        item = self.item_names.lookup_in_slot(info.item, info.player)
        kind = "progression" if info.flags & 1 else "trap" if info.flags & 4 else "useful" if info.flags & 2 else ""
        owner = "your" if self.slot_concerns_self(info.player) else f"{self.player_names[info.player]}'s"
        opens_shop = self.slot_info[info.player].game == GAME and item in SHOP_OPENERS
        return f"{owner} {item}" + (f" ({kind})" if kind else ""), opens_shop

    def hinted_locations(self) -> set[int]:
        """Our own locations that somebody has a hint for and that are still unchecked."""
        hints = self.stored_data.get(f"_read_hints_{self.team}_{self.slot}") or []
        return {hint["location"] for hint in hints if hint["finding_player"] == self.slot and not hint["found"]}

    # ---- the game ----
    def save_folder(self) -> str:
        name = "".join(c if c.isalnum() or c in "-_" else "_" for c in f"{self.slot_info[self.slot].name}")
        return Utils.user_path("Incredicer", f"{name}_{self.slot_data['seed_id']}")

    def find_exe(self) -> str | None:
        import settings
        from .winproc import steam_install
        configured = str(settings.get_settings()["incredicer_options"]["game_exe"])
        if os.path.isfile(configured):
            return os.path.abspath(configured)
        found = steam_install()
        if found:
            return found
        chosen = Utils.open_filename("Select Incredicer.exe", (("Incredicer", (".exe",)),))
        if chosen and os.path.isfile(chosen):
            options = settings.get_settings()["incredicer_options"]
            options.game_exe = type(options).GameExe(chosen)
            settings.get_settings().save()
            return chosen
        return None

    def prepare_folder(self, exe: str) -> str:
        """The game uses a "save" folder in its working directory if there is one, so your normal save stays safe."""
        folder = self.save_folder()
        os.makedirs(os.path.join(folder, "save"), exist_ok=True)
        os.makedirs(os.path.join(folder, "log"), exist_ok=True)
        save = os.path.join(folder, "save", "game.save")
        if not os.path.isfile(save):
            with open(save, "wb") as f:
                f.write(new_save(self.slot_data["seed_id"]))
            normal_settings = os.path.expandvars(r"%USERPROFILE%\AppData\LocalLow\pochi\Incredicer\save\settings.save")
            if os.path.isfile(normal_settings):
                shutil.copyfile(normal_settings, os.path.join(folder, "save", "settings.save"))
        data = os.path.join(folder, "data")
        source = os.path.join(os.path.dirname(exe), "data")
        if not os.path.isfile(os.path.join(data, "texture.data")):
            if os.path.lexists(data):       # a link to an install that has moved
                os.rmdir(data)
            linked = subprocess.run(["cmd", "/c", "mklink", "/J", data, source], capture_output=True,
                                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            if linked.returncode or not os.path.isfile(os.path.join(data, "texture.data")):
                shutil.copytree(source, data, dirs_exist_ok=True)
        return folder

    def start_game(self) -> None:
        if not self.slot_data:
            logger.info("Connect to a room first.")
            return
        if self.session:
            logger.info("The game is already running.")
            return
        if not Utils.is_windows:
            logger.error("Incredicer can only be started on Windows.")
            return
        try:
            exe = self.find_exe()
            if not exe:
                logger.error("Could not find Incredicer.exe. Set game_exe under incredicer_options in host.yaml, "
                             "then type /play.")
                return
            folder = self.prepare_folder(exe)
            env = {key: value for key, value in os.environ.items() if not key.startswith("Steam")}
            subprocess.Popen([exe], cwd=folder, env=env)
            logger.info("Starting Incredicer.")
        except OSError as error:
            logger.error(f"Could not start the game: {error}")

    def drop_game(self) -> None:
        if self.memory:
            self.memory.close()
        self.memory = self.session = self.last_snapshot = None

    def attach(self) -> None:
        """Looks for a running game whose save belongs to this slot. Any other copy is left completely alone."""
        from .winproc import ProcessGone, WindowsMemory, find_processes
        for pid in find_processes():
            if pid in self.foreign:
                continue
            try:
                memory = WindowsMemory(pid)
            except ProcessGone:
                continue
            try:
                if not Game.is_ready(memory):
                    memory.close()
                    continue
                notes: Notes | None = Game(memory).read_notes()
                if notes is None or notes.seed_id != self.slot_data["seed_id"]:
                    self.foreign.add(pid)
                    logger.info("Another copy of Incredicer is running. It belongs to a different save, "
                                "so it will not be touched.")
                    memory.close()
                    continue
                self.session = Session(memory, self.slot_data, self.describe, self.hinted_locations)
                self.memory = memory
                logger.info("Connected to the game.")
                return
            except ProcessGone:
                memory.close()
            except GameError as error:
                self.foreign.add(pid)
                logger.error(str(error))
                memory.close()

    async def sync_game(self) -> None:
        if not self.slot_data or time.monotonic() < self.connected_at + ITEM_LIST_WAIT:
            return
        if not Utils.is_windows:
            if not self.warned_platform:
                self.warned_platform = True
                logger.error("The Incredicer client only works on Windows.")
            return
        online = bool(self.server and self.server.socket and self.slot is not None)
        # The item list is emptied when the connection drops. Keep the last one, so the game keeps its upgrades.
        if online and len(self.items_received) >= len(self.known_items):
            self.known_items = [item.item for item in self.items_received]
        if self.session is None:
            self.attach()
            if self.session is None:
                if self.wants_launch:
                    self.wants_launch = False
                    import settings
                    if settings.get_settings()["incredicer_options"]["auto_launch"]:
                        self.start_game()
                    else:
                        logger.info("Type /play to start the game.")
                return
            self.wants_launch = False
        from .winproc import ProcessGone
        try:
            self.last_snapshot = self.session.tick(self.known_items)
        except ProcessGone:
            logger.info("The game was closed. Type /play to start it again.")
            self.drop_game()
            return
        if online:
            await self.check_locations(self.session.checked)
            if self.session.goal_reached and not self.finished_game:
                self.finished_game = True
                await self.send_msgs([{"cmd": "StatusUpdate", "status": ClientStatus.CLIENT_GOAL}])


async def game_loop(ctx: IncredicerContext) -> None:
    while not ctx.exit_event.is_set():
        try:
            await ctx.sync_game()
        except Exception as error:
            logger.exception(error)
            ctx.drop_game()
            await asyncio.sleep(5)
        await asyncio.sleep(POLL_SECONDS)


async def main(args) -> None:
    ctx = IncredicerContext(args.connect, args.password)
    ctx.auth = args.name
    ctx.server_task = asyncio.create_task(server_loop(ctx), name="server loop")
    if gui_enabled:
        ctx.run_gui()
    ctx.run_cli()
    loop = asyncio.create_task(game_loop(ctx), name="game loop")
    await ctx.exit_event.wait()
    ctx.drop_game()
    await loop
    await ctx.shutdown()


def launch(*launch_args: str) -> None:
    import colorama
    from CommonClient import handle_url_arg
    Utils.init_logging("IncredicerClient", exception_logger="Client")
    parser = get_base_parser(description="Incredicer Archipelago Client")
    parser.add_argument("--name", default=None, help="Slot name to connect as.")
    parser.add_argument("url", nargs="?", help="Archipelago connection url")
    args = handle_url_arg(parser.parse_args(launch_args or sys.argv[1:]), parser)
    colorama.just_fix_windows_console()
    asyncio.run(main(args))
    colorama.deinit()
