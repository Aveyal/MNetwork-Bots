#!/usr/bin/python3
from shared.bot_class import * # pyright: ignore[reportMissingImports]
from shared.auth import * # pyright: ignore[reportMissingImports]
import time
import os
import json
import traceback
import aiohttp
from asyncio import create_task as fire, sleep, run

password = os.getenv("PASS")
last_crash = 0
open_websockets = []

def send_dm(ws, username, content):
    sendit = {
        "type": "direct_message",
        "content": {
            "username": username,
            "message": content
        }
    }
    fire(ws.send_str(json.dumps(sendit)))

async def accept_request(ws, client, name):
    payload = {
        "friend_name": name,
        "message": "Relay is accepting a friend request"
    }
    welcome = "Hi, I'm Relay, a DM bot. Try sending the command \"ping\". I only work with the new frontend."
    resp = await client.post("/add-friend", json=payload, raw=1)
    print("STATUS OF ACCEPTING FRIEND REQUEST: "+str(resp.status))
    if resp.status == 500:
        print("Bro what")
        client.notify(f"we got the 500 error again with {name}")
        send_dm(ws, name, welcome)
        client.friendlist = await client.get("/friends")
    elif resp.status != 200:
        body = await resp.text()
        client.notify(f"Failed to accept friend request for {name}: {body}")
    else:
        client.notify(f"Accepted friend request from {name}")
        send_dm(ws, name, welcome)
        client.friendlist = await client.get("/friends")

async def notify_me2(message):
    async with aiohttp.ClientSession() as s: # type: ignore
        print(message)
        try:
            await s.post("ntfy server", data=message)
        except BaseException as e:
            print(e)

async def type(ws, to, before=0.4, after=0.7):
    await sleep(before)
    fire(ws.send_str(f'{{"type":"typing","content":"{to}"}}'))
    await sleep(after)

async def pingsomeone(ws, client, content, thor):
    await type(ws, thor)
    if len(content) > 4:
        name = content[5:]
        if name == "me":
            send_dm(ws, thor, "Ok what the heck")
            return
        checks = list(zip(*[(d["displayName"], d["username"], d["id"],) for d in client.friendlist]))
        multi = 0
        uin=1
        onames = []
        if name[0] in "@#": 
            name = name[1:]
            if name[0] == "#":
                uin=2
                checks = checks[-1:]+checks[:-1]
            else:
                checks.insert(0, checks.pop(1))
                uin=0
        for l in checks:
            anames = [uname for tname, uname in zip(l, checks[uin]) if str(tname).lower() == name]
            if len(anames) > 1: multi = 1; onames = anames
            elif len(anames) == 1:
                send_dm(ws, anames[0], f"Ping from @{thor}.")
                send_dm(ws, thor, "Ping successful (i think)")
                return
        if multi:
            send_dm(ws, thor, "Multiple people in my friend list have that display name:\n\n"+"\n\n".join([f"@{n}" for n in onames]))
        else:
            send_dm(ws, thor, "I don't have that person in my friend list, sorry.")
    else:
        send_dm(ws, thor, "pong")

async def run_bot():
    with open("main.pid", "w") as f:
        f.write(str(os.getpid()))
    token = load_session("Relay") # type: ignore

    if token is None or not await validate_session(token, "Relay"): # type: ignore
        token = await login("Relay", password) # type: ignore

    client = BotClient(token, "Relay") # type: ignore
    await client.refresh("Relay", password)
    client.notify("Relay started.")
    client.friendlist = await client.get("/friends")
    try:
        async with client.session.ws_connect('wss://api.maltion.com/mnetwork-live-presence', headers={"Cookie": f"session_token={client.token}"}) as ws:
            async for msg in ws:
                if msg.type == aiohttp.WSMsgType.TEXT:
                    dat = msg.json()
                    if dat["type"] == "direct_message" and dat["content"]["username"] != "Relay":
                        content = dat["content"]["content"].strip().lower()
                        if content[:4] == "ping":
                            fire(pingsomeone(ws, client, content, dat["content"]["username"]))
                        elif content == "a,.uhcrs":
                            client.notify(str([d["username"] for d in client.friendlist]))
                    elif dat["type"] == "notification" and dat["content"].endswith(" has sent you a friend request"):
                        fire(accept_request(ws, client, dat["content"][1:-30].lower()))
    except aiohttp.WSServerHandshakeError as e:
        client.notify(f"websocket error: {e.status}")
        raise e
        

async def main():
    last_crash = 0
    while True:
        try:
            await run_bot()
        except Exception as e:
            traceback.print_exc()
            now = time.time()
            if now - last_crash > 20:
                fire(notify_me2(f"Relay crashed: {e}"))
                last_crash = now
            print("Restarting in 30 seconds...")
            await sleep(30)

if __name__ == "__main__":
    run(main())
else:
    print("what are you doing, this is not how you run this")
