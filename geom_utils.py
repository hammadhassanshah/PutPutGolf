"""Procedural geometry helpers for Putt Putt Golf."""

import math

from panda3d.core import (
    Geom,
    GeomNode,
    GeomTriangles,
    GeomVertexData,
    GeomVertexFormat,
    GeomVertexWriter,
    NodePath,
)


def new_vertex_data(name):
    fmt = GeomVertexFormat.getV3n3()
    vdata = GeomVertexData(name, fmt, Geom.UHStatic)
    return vdata


def make_box(size_x, size_y, size_z, name="box"):
    hx, hy, hz = size_x / 2.0, size_y / 2.0, size_z / 2.0

    corners = [
        (-hx, -hy, -hz), (hx, -hy, -hz), (hx, hy, -hz), (-hx, hy, -hz),
        (-hx, -hy, hz), (hx, -hy, hz), (hx, hy, hz), (-hx, hy, hz),
    ]
    faces = [
        ((0, 1, 2, 3), (0, 0, -1)),
        ((4, 5, 6, 7), (0, 0, 1)),
        ((0, 1, 5, 4), (0, -1, 0)),
        ((2, 3, 7, 6), (0, 1, 0)),
        ((1, 2, 6, 5), (1, 0, 0)),
        ((3, 0, 4, 7), (-1, 0, 0)),
    ]

    vdata = new_vertex_data(name)
    vwriter = GeomVertexWriter(vdata, "vertex")
    nwriter = GeomVertexWriter(vdata, "normal")
    tris = GeomTriangles(Geom.UHStatic)

    vidx = 0
    for idx, normal in faces:
        for ci in idx:
            cx, cy, cz = corners[ci]
            vwriter.addData3(cx, cy, cz)
            nwriter.addData3(*normal)
        tris.addVertices(vidx, vidx + 1, vidx + 2)
        tris.addVertices(vidx, vidx + 2, vidx + 3)
        vidx += 4

    geom = Geom(vdata)
    geom.addPrimitive(tris)
    node = GeomNode(name)
    node.addGeom(geom)
    return NodePath(node)


def make_disc(radius, name="disc", segments=64, z=0.0):
    vdata = new_vertex_data(name)
    vwriter = GeomVertexWriter(vdata, "vertex")
    nwriter = GeomVertexWriter(vdata, "normal")
    tris = GeomTriangles(Geom.UHStatic)

    vwriter.addData3(0, 0, z)
    nwriter.addData3(0, 0, 1)
    for i in range(segments + 1):
        ang = (i / segments) * 2.0 * math.pi
        vwriter.addData3(radius * math.cos(ang), radius * math.sin(ang), z)
        nwriter.addData3(0, 0, 1)

    for i in range(1, segments + 1):
        tris.addVertices(0, i, i + 1)

    geom = Geom(vdata)
    geom.addPrimitive(tris)
    node = GeomNode(name)
    node.addGeom(geom)
    return NodePath(node)


def make_plane(size_x, size_y, name="plane", z=0.0):
    hx, hy = size_x / 2.0, size_y / 2.0
    vdata = new_vertex_data(name)
    vwriter = GeomVertexWriter(vdata, "vertex")
    nwriter = GeomVertexWriter(vdata, "normal")
    tris = GeomTriangles(Geom.UHStatic)

    pts = [(-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy)]
    for px, py in pts:
        vwriter.addData3(px, py, z)
        nwriter.addData3(0, 0, 1)
    tris.addVertices(0, 1, 2)
    tris.addVertices(0, 2, 3)

    geom = Geom(vdata)
    geom.addPrimitive(tris)
    node = GeomNode(name)
    node.addGeom(geom)
    return NodePath(node)


def make_sphere(radius, name="sphere", lat=16, lon=24):
    vdata = new_vertex_data(name)
    vwriter = GeomVertexWriter(vdata, "vertex")
    nwriter = GeomVertexWriter(vdata, "normal")
    tris = GeomTriangles(Geom.UHStatic)

    for i in range(lat + 1):
        theta = math.pi * i / lat
        st, ct = math.sin(theta), math.cos(theta)
        for j in range(lon + 1):
            phi = 2.0 * math.pi * j / lon
            sp, cp = math.sin(phi), math.cos(phi)
            x, y, z = st * cp, st * sp, ct
            vwriter.addData3(radius * x, radius * y, radius * z)
            nwriter.addData3(x, y, z)

    row = lon + 1
    for i in range(lat):
        for j in range(lon):
            a = i * row + j
            b = a + 1
            c = a + row
            d = c + 1
            tris.addVertices(a, c, b)
            tris.addVertices(b, c, d)

    geom = Geom(vdata)
    geom.addPrimitive(tris)
    node = GeomNode(name)
    node.addGeom(geom)
    return NodePath(node)
