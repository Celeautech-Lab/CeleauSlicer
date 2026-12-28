<!-- words: network wifi moonraker bambu prusalink octoprint duet elegoo creality flashforge ip address access code developer mode camera -->
[Documentation](index.md) › Printers

# Connect a printer

Send, start and follow a print from the application, on the local network.

> **Not tested on a real printer.** Only tried with simulated printers.

![The Printer page, with simulated printers](../../media/printer.png)

1. On the **Printer** page, press **Add a printer**. **Recognize** finds the kind of printer from its address.
2. Press **Connect**. Nothing is sent before.
3. Choose a file, or generate the series, then send it, or send and print. Several printers can start the same series after one confirmation.

| Printers | Connection | On the printer |
| --- | --- | --- |
| Klipper: Voron, QIDI, Sovol, Elegoo Neptune 4, Snapmaker U1, rooted Creality… | Moonraker | API key if you set one |
| **Bambu Lab** (X1, P1, A1, P2, H2…) | MQTT and FTPS | LAN Only **and** Developer Mode, access code |
| **Bambu Lab, without Developer Mode** | `.gcode.3mf` opened in Bambu Connect, Bambu Studio, or copied to a card | nothing |
| Prusa MK4, MK3.9, MINI, XL, CORE One | PrusaLink | user name and password |
| Creality K1, K2, Hi, Ender-3 V3 / KE, original firmware | WebSocket of the maker | nothing |
| Elegoo Centauri Carbon, Centauri Carbon 2 | SDCP, or MQTT of the printer | access code (2) |
| FlashForge Adventurer 5M, 5M Pro, AD5X | HTTP of the maker | serial number and check code; origin in the middle of the bed |
| Duet (RepRapFirmware 3+) | HTTP | password if you set one |
| Any USB printer | OctoPrint | API key |

## Good to know

- **Bambu Lab.** Since 2025, their firmware refuses the orders of other software unless Developer Mode is on, and this mode takes the printer off the cloud. This application does not try to go around it. The AMS trays are read, matched by material and color, and shown before the start. A file made for one model is refused by another one: their start sequences are not compatible. The first connection stores the certificate of the printer; a different one later is refused.
- **Number of the part.** Klipper, OctoPrint and Duet say where they are in the file: the number is exact. The others only give the time: it is marked ≈.
- **Camera:** shown when the printer declares one, only while the page is open.

## Limits

- Not available: Anycubic (its local mode needs a certificate taken out of its own slicer), printers with only a cloud connection, USB without OctoPrint, H.264 cameras (X1, P2, H2).
- Most of these connections are not encrypted: anyone on the same network can read them. Public Internet addresses are refused.
- The addresses, keys and codes stay on this computer, in clear, never in a `.celeau` file.

The protocols of Bambu Lab, Creality and Elegoo are not all published by their makers. Sources: [The Printer Protocol Orchard](https://github.com/ChestnutLabs/printer-protocol-orchard) by Chestnut Labs (MIT / CC BY 4.0), [OpenBambuAPI](https://github.com/Doridian/OpenBambuAPI), [Bambu Lab on third-party software](https://wiki.bambulab.com/en/software/third-party-integration), [FlashForge API documentation](https://github.com/parallel-7/flashforge-api-docs), [PrusaLink](https://github.com/prusa3d/Prusa-Link-Web), [OctoPrint](https://docs.octoprint.org/en/master/api/).
