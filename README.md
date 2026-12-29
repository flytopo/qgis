# FlyTopo for QGIS

Send areas from QGIS to the [FlyTopo Hub](https://flytopo.com) Planner and bring your saved missions to the map.

FlyTopo Hub plans drone mapping missions for the DJI Fly Waypoint mode. This plugin connects it to QGIS:

- **Areas:** select a polygon and open it in the Planner, in the browser. Holes become keep-out areas.
- **Corridors:** select a line to plan a corridor.
- **Several areas at once:** save up to 200 features as missions, already in a folder.
- **Updates:** changed an area in QGIS after saving the mission? Update it with one click.
- **Saved missions:** see them in a list and on the map, with the time, distance and batteries of each one.
- **FlyTopo Studio:** on the Studio plan, send a vector layer to the Map of FlyTopo Studio on the same computer (Windows).

The panel is available in English, Portuguese and Spanish, following the QGIS language.

## Requirements

- QGIS 3.22 or later, including QGIS 4
- An internet connection and a FlyTopo account on the PRO or Studio plan (or the PRO trial). You sign in with the browser
- No external Python packages and no binaries

## How to use

1. In QGIS, open **Plugins > Manage and Install Plugins**, search for **FlyTopo** and install it.
2. Click the FlyTopo icon (or **Web > FlyTopo**) and sign in.
3. Pick a polygon or line layer, select the features and click **Open in Planner**.

Full guide: [flytopo.com/documentacao](https://flytopo.com/documentacao#plugin-qgis)

## Privacy

The plugin only sends what you choose, when you click the button. A layer sent to FlyTopo Studio does not leave the
computer: it goes through a file in `.flytopo/qgis`, in your user folder, which Studio deletes after reading it. The sign-in token is kept in the QGIS authentication
database. The key in `flytopo/config.py` is a public client key, the same one the website serves to every visitor: it
grants no access without a login.

## Development

```
python3 -m unittest discover -s tests
```

The tests do not need QGIS. `flytopo/` is exactly what goes into the package on plugins.qgis.org.

## Problems and suggestions

Open an [issue](https://github.com/flytopo/qgis/issues). Please do not include your e-mail, coordinates or other private
data in a public issue.

## License

GPL-2.0-or-later. See [LICENSE](LICENSE).
