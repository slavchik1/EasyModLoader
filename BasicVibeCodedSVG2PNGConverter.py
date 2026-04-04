def SVG2PNG(svg_text, output_size=512, as_tk_photoimage=False, master=None):
    """
    Convert SVG text to PNG bytes or to tkinter.PhotoImage.

    Args:
        svg_text: SVG document as a string.
        output_size: Target size. If int, scales longest side to that value.
            If (width, height), uses that exact size.
        as_tk_photoimage: If True, return tkinter.PhotoImage instead of PNG bytes.
        master: Optional tkinter master for PhotoImage.

    Returns:
        PNG bytes by default, or tkinter.PhotoImage when as_tk_photoimage=True.

    Notes:
        This is a compact pure-Python renderer for the subset used by
        planet.svg and question_mark.svg: path, rect, clipPath, mask,
        fills, strokes, fill-opacity, stroke-width, and cubic Bezier curves.
    """
    import base64
    import math
    import struct
    import tkinter as tk
    import xml.etree.ElementTree as ET
    import zlib

    svg_ns = {"svg": "http://www.w3.org/2000/svg"}
    transparent = "none"

    def parse_viewbox(root):
        view_box = root.attrib.get("viewBox")
        if not view_box:
            width = float(root.attrib.get("width", "512"))
            height = float(root.attrib.get("height", "512"))
            return 0.0, 0.0, width, height
        min_x, min_y, width, height = map(float, view_box.replace(",", " ").split())
        return min_x, min_y, width, height

    def resolve_output_size(view_width, view_height):
        if isinstance(output_size, int):
            scale = output_size / max(view_width, view_height)
            return max(1, round(view_width * scale)), max(1, round(view_height * scale))
        if isinstance(output_size, tuple):
            return max(1, int(output_size[0])), max(1, int(output_size[1]))
        return max(1, round(view_width)), max(1, round(view_height))

    def flatten_cubic(p0, p1, p2, p3, steps=24):
        points = []
        for index in range(1, steps + 1):
            t = index / steps
            mt = 1.0 - t
            x = (
                mt * mt * mt * p0[0]
                + 3.0 * mt * mt * t * p1[0]
                + 3.0 * mt * t * t * p2[0]
                + t * t * t * p3[0]
            )
            y = (
                mt * mt * mt * p0[1]
                + 3.0 * mt * mt * t * p1[1]
                + 3.0 * mt * t * t * p2[1]
                + t * t * t * p3[1]
            )
            points.append((x, y))
        return points

    def tokenize_path(path_data):
        tokens = []
        current = []
        for char in path_data:
            if char.isalpha():
                if current:
                    tokens.append("".join(current))
                    current.clear()
                tokens.append(char)
                continue
            if char in ", \t\r\n":
                if current:
                    tokens.append("".join(current))
                    current.clear()
                continue
            if char == "-" and current and current[-1] not in "eE":
                tokens.append("".join(current))
                current = ["-"]
                continue
            current.append(char)
        if current:
            tokens.append("".join(current))
        return tokens

    def parse_path(path_data):
        tokens = tokenize_path(path_data)
        index = 0
        command = ""
        current = (0.0, 0.0)
        start = (0.0, 0.0)
        subpaths = []
        points = []

        def read_number():
            nonlocal index
            value = float(tokens[index])
            index += 1
            return value

        while index < len(tokens):
            token = tokens[index]
            if token.isalpha():
                command = token
                index += 1
            if command in {"M", "m"}:
                x = read_number()
                y = read_number()
                current = (current[0] + x, current[1] + y) if command == "m" else (x, y)
                start = current
                if points:
                    subpaths.append(points)
                points = [current]
                command = "l" if command == "m" else "L"
            elif command in {"L", "l"}:
                x = read_number()
                y = read_number()
                current = (current[0] + x, current[1] + y) if command == "l" else (x, y)
                points.append(current)
            elif command in {"H", "h"}:
                x = read_number()
                current = (current[0] + x, current[1]) if command == "h" else (x, current[1])
                points.append(current)
            elif command in {"V", "v"}:
                y = read_number()
                current = (current[0], current[1] + y) if command == "v" else (current[0], y)
                points.append(current)
            elif command in {"C", "c"}:
                x1 = read_number()
                y1 = read_number()
                x2 = read_number()
                y2 = read_number()
                x = read_number()
                y = read_number()
                if command == "c":
                    p1 = (current[0] + x1, current[1] + y1)
                    p2 = (current[0] + x2, current[1] + y2)
                    p3 = (current[0] + x, current[1] + y)
                else:
                    p1 = (x1, y1)
                    p2 = (x2, y2)
                    p3 = (x, y)
                points.extend(flatten_cubic(current, p1, p2, p3))
                current = p3
            elif command in {"Z", "z"}:
                if points and points[0] != points[-1]:
                    points.append(points[0])
                current = start
                subpaths.append(points)
                points = []
                command = ""
            else:
                raise ValueError(f"Unsupported SVG path command: {command!r}")

        if points:
            if len(points) > 1 and points[0] != points[-1]:
                points.append(points[0])
            subpaths.append(points)

        return [subpath for subpath in subpaths if len(subpath) >= 2]

    def rect_to_path(element):
        x = float(element.attrib.get("x", "0"))
        y = float(element.attrib.get("y", "0"))
        width = float(element.attrib.get("width", "0"))
        height = float(element.attrib.get("height", "0"))
        return [[
            (x, y),
            (x + width, y),
            (x + width, y + height),
            (x, y + height),
            (x, y),
        ]]

    def element_paths(element):
        tag = element.tag.rsplit("}", 1)[-1]
        if tag == "path":
            return parse_path(element.attrib["d"])
        if tag == "rect":
            return rect_to_path(element)
        raise ValueError(f"Unsupported SVG element: {tag}")

    def parse_color(value):
        if not value or value == transparent:
            return 0
        value = value.strip().lower()
        if value in {"#000000", "black"}:
            return 255
        if value in {"#ffffff", "white"}:
            return 0
        raise ValueError(f"Unsupported color: {value}")

    def parse_opacity(value, default=1.0):
        if value is None:
            return default
        return max(0.0, min(1.0, float(value)))

    def path_segments(subpaths):
        segments = []
        for subpath in subpaths:
            for index in range(len(subpath) - 1):
                segments.append((subpath[index], subpath[index + 1]))
        return segments

    def point_segment_distance_sq(px, py, a, b):
        ax, ay = a
        bx, by = b
        dx = bx - ax
        dy = by - ay
        if dx == 0.0 and dy == 0.0:
            return (px - ax) ** 2 + (py - ay) ** 2
        t = ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)
        t = 0.0 if t < 0.0 else 1.0 if t > 1.0 else t
        nearest_x = ax + t * dx
        nearest_y = ay + t * dy
        return (px - nearest_x) ** 2 + (py - nearest_y) ** 2

    def fill_polygon_mask(mask, width, height, subpaths, alpha):
        for y in range(height):
            scan_y = y + 0.5
            intersections = []
            for subpath in subpaths:
                for index in range(len(subpath) - 1):
                    x1, y1 = subpath[index]
                    x2, y2 = subpath[index + 1]
                    if y1 == y2:
                        continue
                    if (y1 <= scan_y < y2) or (y2 <= scan_y < y1):
                        t = (scan_y - y1) / (y2 - y1)
                        intersections.append(x1 + t * (x2 - x1))
            intersections.sort()
            for index in range(0, len(intersections) - 1, 2):
                left = math.ceil(intersections[index] - 0.5)
                right = math.floor(intersections[index + 1] - 0.5)
                if right < 0 or left >= width:
                    continue
                left = max(left, 0)
                right = min(right, width - 1)
                row_offset = y * width
                for x in range(left, right + 1):
                    current = row_offset + x
                    if alpha > mask[current]:
                        mask[current] = alpha

    def stroke_path_mask(mask, width, height, subpaths, stroke_width, alpha):
        if stroke_width <= 0.0:
            return
        radius = stroke_width / 2.0
        radius_sq = radius * radius
        for a, b in path_segments(subpaths):
            min_x = max(0, math.floor(min(a[0], b[0]) - radius - 1))
            max_x = min(width - 1, math.ceil(max(a[0], b[0]) + radius + 1))
            min_y = max(0, math.floor(min(a[1], b[1]) - radius - 1))
            max_y = min(height - 1, math.ceil(max(a[1], b[1]) + radius + 1))
            for y in range(min_y, max_y + 1):
                py = y + 0.5
                row_offset = y * width
                for x in range(min_x, max_x + 1):
                    px = x + 0.5
                    if point_segment_distance_sq(px, py, a, b) <= radius_sq:
                        current = row_offset + x
                        if alpha > mask[current]:
                            mask[current] = alpha

    def combine_mask_inplace(base, overlay):
        for index in range(len(base)):
            base[index] = (base[index] * overlay[index]) // 255

    def alpha_composite_inplace(base, overlay):
        for index in range(len(base)):
            src = overlay[index]
            if src == 0:
                continue
            dst = base[index]
            base[index] = src + ((255 - src) * dst) // 255

    def downsample(mask, width, height, supersample):
        if supersample == 1:
            return mask, width, height
        final_width = width // supersample
        final_height = height // supersample
        result = bytearray(final_width * final_height)
        samples = supersample * supersample
        for y in range(final_height):
            for x in range(final_width):
                total = 0
                for dy in range(supersample):
                    row_offset = (y * supersample + dy) * width
                    for dx in range(supersample):
                        total += mask[row_offset + x * supersample + dx]
                result[y * final_width + x] = total // samples
        return result, final_width, final_height

    def scale_subpaths(subpaths, min_x, min_y, scale_x, scale_y):
        scaled = []
        for subpath in subpaths:
            scaled.append([((x - min_x) * scale_x, (y - min_y) * scale_y) for x, y in subpath])
        return scaled

    def defs_by_id(root, tag_name):
        result = {}
        for element in root.findall(f".//svg:{tag_name}", svg_ns):
            element_id = element.attrib.get("id")
            if element_id:
                result[element_id] = element
        return result

    def render_shape_mask(element, width, height, min_x, min_y, scale_x, scale_y):
        subpaths = scale_subpaths(element_paths(element), min_x, min_y, scale_x, scale_y)
        shape_mask = bytearray(width * height)

        fill_alpha = parse_opacity(element.attrib.get("fill-opacity")) if parse_color(element.attrib.get("fill")) else 0.0
        if fill_alpha > 0.0:
            fill_polygon_mask(shape_mask, width, height, subpaths, round(fill_alpha * 255))

        stroke_width = float(element.attrib.get("stroke-width", "0")) * ((scale_x + scale_y) / 2.0)
        stroke_alpha = parse_opacity(element.attrib.get("stroke-opacity")) if parse_color(element.attrib.get("stroke")) else 0.0
        if stroke_alpha > 0.0 and stroke_width > 0.0:
            stroke_path_mask(shape_mask, width, height, subpaths, stroke_width, round(stroke_alpha * 255))

        return shape_mask

    def render_filled_geometry_mask(element, width, height, min_x, min_y, scale_x, scale_y, alpha=255):
        subpaths = scale_subpaths(element_paths(element), min_x, min_y, scale_x, scale_y)
        mask = bytearray(width * height)
        fill_polygon_mask(mask, width, height, subpaths, alpha)
        return mask

    def render_mask_element(mask_element, width, height, min_x, min_y, scale_x, scale_y):
        result = bytearray(width * height)
        for child in mask_element:
            tag = child.tag.rsplit("}", 1)[-1]
            if tag not in {"path", "rect"}:
                continue
            fill = child.attrib.get("fill", "").lower()
            if fill in {"#ffffff", "white"}:
                child_mask = render_filled_geometry_mask(child, width, height, min_x, min_y, scale_x, scale_y)
                for index, value in enumerate(child_mask):
                    if value > result[index]:
                        result[index] = value
            elif fill in {"#000000", "black"}:
                child_mask = render_filled_geometry_mask(child, width, height, min_x, min_y, scale_x, scale_y)
                for index, value in enumerate(child_mask):
                    result[index] = max(0, result[index] - value)
        return result

    def render_group(group, canvas, clip_defs, mask_defs, width, height, min_x, min_y, scale_x, scale_y, inherited_clip=None, inherited_mask=None):
        active_clip = inherited_clip
        clip_path = group.attrib.get("clip-path")
        if clip_path and clip_path.startswith("url(#") and clip_path.endswith(")"):
            clip_id = clip_path[5:-1]
            clip_element = clip_defs.get(clip_id)
            if clip_element is not None:
                clip_mask = bytearray([255]) * (width * height)
                local_clip = bytearray(width * height)
                for child in clip_element:
                    child_tag = child.tag.rsplit("}", 1)[-1]
                    if child_tag in {"path", "rect"}:
                        child_mask = render_filled_geometry_mask(child, width, height, min_x, min_y, scale_x, scale_y)
                        alpha_composite_inplace(local_clip, child_mask)
                combine_mask_inplace(clip_mask, local_clip)
                if active_clip is None:
                    active_clip = clip_mask
                else:
                    combined = bytearray(active_clip)
                    combine_mask_inplace(combined, clip_mask)
                    active_clip = combined

        active_mask = inherited_mask
        mask_ref = group.attrib.get("mask")
        if mask_ref and mask_ref.startswith("url(#") and mask_ref.endswith(")"):
            mask_id = mask_ref[5:-1]
            mask_element = mask_defs.get(mask_id)
            if mask_element is not None:
                group_mask = render_mask_element(mask_element, width, height, min_x, min_y, scale_x, scale_y)
                if active_mask is None:
                    active_mask = group_mask
                else:
                    combined = bytearray(active_mask)
                    combine_mask_inplace(combined, group_mask)
                    active_mask = combined

        for child in group:
            tag = child.tag.rsplit("}", 1)[-1]
            if tag == "g":
                render_group(
                    child,
                    canvas,
                    clip_defs,
                    mask_defs,
                    width,
                    height,
                    min_x,
                    min_y,
                    scale_x,
                    scale_y,
                    active_clip,
                    active_mask,
                )
                continue
            if tag not in {"path", "rect"}:
                continue
            child_mask = render_shape_mask(child, width, height, min_x, min_y, scale_x, scale_y)
            if active_clip is not None:
                combine_mask_inplace(child_mask, active_clip)
            if active_mask is not None:
                combine_mask_inplace(child_mask, active_mask)
            alpha_composite_inplace(canvas, child_mask)

    def encode_png_rgba(alpha_mask, width, height):
        raw = bytearray()
        for y in range(height):
            raw.append(0)
            row_offset = y * width
            for x in range(width):
                alpha = alpha_mask[row_offset + x]
                raw.extend((0, 0, 0, alpha))

        def chunk(chunk_type, data):
            return (
                struct.pack(">I", len(data))
                + chunk_type
                + data
                + struct.pack(">I", zlib.crc32(chunk_type + data) & 0xFFFFFFFF)
            )

        ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
        idat = zlib.compress(bytes(raw), level=9)
        return b"".join([
            b"\x89PNG\r\n\x1a\n",
            chunk(b"IHDR", ihdr),
            chunk(b"IDAT", idat),
            chunk(b"IEND", b""),
        ])

    root = ET.fromstring(svg_text)
    min_x, min_y, view_width, view_height = parse_viewbox(root)
    width, height = resolve_output_size(view_width, view_height)

    supersample = 2 if max(width, height) <= 768 else 1
    work_width = width * supersample
    work_height = height * supersample
    scale_x = work_width / view_width
    scale_y = work_height / view_height

    clip_defs = defs_by_id(root, "clipPath")
    mask_defs = defs_by_id(root, "mask")
    canvas = bytearray(work_width * work_height)

    render_group(
        root,
        canvas,
        clip_defs,
        mask_defs,
        work_width,
        work_height,
        min_x,
        min_y,
        scale_x,
        scale_y,
    )

    alpha_mask, final_width, final_height = downsample(canvas, work_width, work_height, supersample)
    png_bytes = encode_png_rgba(alpha_mask, final_width, final_height)

    if as_tk_photoimage:
        return tk.PhotoImage(master=master, data=base64.b64encode(png_bytes).decode("ascii"), format="png")
    return png_bytes
