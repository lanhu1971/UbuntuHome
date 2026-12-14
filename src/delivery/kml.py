"""Export the same WGS 84 features as the delivery GeoJSON layers."""

from html import escape
import xml.etree.ElementTree as ET


def write_kml(path, plan, points, segments):
    root = ET.Element("kml", xmlns="http://www.opengis.net/kml/2.2")
    document = ET.SubElement(root, "Document")
    ET.SubElement(document, "name").text = f"Delivery {plan['plan_id']}"
    credit = plan.get("road_attribution", "")
    if credit:
        ET.SubElement(document, "description").text = escape(credit)

    # KML stores colour bytes in alpha, blue, green, red order.
    colors = ("ffb27200", "ff0c41c2", "ff785600", "ffed3a7c")
    vehicles = {route["vehicle_id"]: i for i, route in enumerate(plan["routes"])}
    last = {r["vehicle_id"]: len(r["stops"]) - 1 for r in plan["routes"]}
    for collection in (points, segments):
        for feature in collection["features"]:
            props = feature["properties"]
            geometry = feature["geometry"]
            vehicle = props["vehicle_id"]
            label = f'{props["vehicle"]} [{vehicle}]'
            mark = ET.SubElement(document, "Placemark")
            name = ET.SubElement(mark, "name")
            description = ET.SubElement(mark, "description")
            coords = geometry["coordinates"]
            if geometry["type"] == "Point":
                order = props["sequence"]
                prefix = "D · " if order in (0, last[vehicle]) else f"{order}．"
                name.text = f'{prefix}{props["name"]} · {label}'
                hour, minute = divmod(props["arrival_min"], 60)
                description.text = f"Arrival {hour:02}:{minute:02}"
                coords = [coords]
            else:
                name.text = f'{label} · {props["from_sequence"]} → {props["to_sequence"]}'
                description.text = escape(f'{props["geometry_source"]} {credit}'.strip())
                style = ET.SubElement(ET.SubElement(mark, "Style"), "LineStyle")
                ET.SubElement(style, "color").text = colors[vehicles[vehicle] % len(colors)]
                ET.SubElement(style, "width").text = "5"
            shape = ET.SubElement(mark, geometry["type"])
            ET.SubElement(shape, "coordinates").text = " ".join(
                f"{lon},{lat},0" for lon, lat in coords
            )
    ET.ElementTree(root).write(path, encoding="utf-8", xml_declaration=True)
