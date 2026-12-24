# Incredicer Setup Guide

## Required

* Incredicer 1.0.4 on Steam (Windows)
* Archipelago 0.6.4 or newer
* `incredicer.apworld`

## Installation

Double-click `incredicer.apworld`, or put it in Archipelago's `custom_worlds` folder. Restart the Archipelago Launcher.
No game files are changed.

## Playing

1. Open **Incredicer Client** from the Archipelago Launcher and connect to your room.
2. The client finds the game in your Steam library and starts it. If it cannot find it, it asks for `Incredicer.exe`.
3. Leave the client open while you play.

**Always start the game through the client**, not through Steam. Every slot gets its own save in the `Incredicer` folder
of your Archipelago user folder, so your normal save is never touched. Steam achievements are off in these games.

If you close the game, type `/play` in the client to start it again. `/progress` shows how much of the tree you have.

## Settings in host.yaml

* `game_exe`: where the game is, if the client cannot find it
* `auto_launch`: start the game right after connecting (on by default)
