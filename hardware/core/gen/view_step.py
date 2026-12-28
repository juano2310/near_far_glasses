#!/usr/bin/env python3
"""Shaded view of a STEP file: view_step.py in.step out.png "x,y,z" (view direction) "ux,uy,uz" [zoom] [w,h]. A seventh argument lifts dark colours (0..1). Needs cadquery with VTK; run under xvfb-run if there is no display."""
import pathlib, sys
import cadquery as cq, vtk
SRC, OUT = sys.argv[1:3]; VD = [float(v) for v in sys.argv[3].split(",")]; UP = [float(v) for v in sys.argv[4].split(",")]; ZO = float(sys.argv[5]) if len(sys.argv) > 5 else 1.0; WH = [int(v) for v in sys.argv[6].split(",")] if len(sys.argv) > 6 else [1800, 1000]; LIFT = float(sys.argv[7]) if len(sys.argv) > 7 else 0.0
from OCP.STEPCAFControl import STEPCAFControl_Reader
from OCP.TDocStd import TDocStd_Document
from OCP.TCollection import TCollection_ExtendedString
from OCP.XCAFDoc import XCAFDoc_DocumentTool, XCAFDoc_ColorSurf, XCAFDoc_ColorGen
from OCP.XCAFPrs import XCAFPrs_DocumentExplorer, XCAFPrs_DocumentExplorerFlags_OnlyLeafNodes
from OCP.Quantity import Quantity_Color
from OCP.TopLoc import TopLoc_Location
doc = TDocStd_Document(TCollection_ExtendedString("x")); rd = STEPCAFControl_Reader(); rd.SetColorMode(True); rd.ReadFile(SRC); rd.Transfer(doc)
ct = XCAFDoc_DocumentTool.ColorTool_s(doc.Main())
def color(sh):
    q = Quantity_Color()
    for k in (XCAFDoc_ColorSurf, XCAFDoc_ColorGen):
        if ct.GetColor(sh, k, q): return (q.Red(), q.Green(), q.Blue())
r = vtk.vtkRenderer(); r.SetBackground(0.94, 0.935, 0.92)
def add(shape, col, loc):
    s = cq.Shape.cast(shape); pd = s.moved(cq.Location(loc)).toVtkPolyData(0.02, 0.2, True)
    m = vtk.vtkPolyDataMapper(); m.SetInputData(pd); m.ScalarVisibilityOff(); t = vtk.vtkActor(); t.SetMapper(m); p = t.GetProperty()
    col = tuple(max(c, 0)**(1/2.2) for c in col); col = tuple(LIFT+(1-LIFT)*c for c in col); p.SetColor(*col); p.SetAmbient(0.25); p.SetDiffuse(0.8); p.SetSpecular(0.3); p.SetSpecularPower(25); r.AddActor(t)
ex = XCAFPrs_DocumentExplorer(doc, XCAFPrs_DocumentExplorerFlags_OnlyLeafNodes)
from OCP.XCAFDoc import XCAFDoc_ShapeTool
while ex.More():
    n = ex.Current(); sh = XCAFDoc_ShapeTool.GetShape_s(n.RefLabel); base = color(sh) or (0.75, 0.75, 0.73)
    for so in cq.Shape.cast(sh).Solids() or [cq.Shape.cast(sh)]:
        cs = color(so.wrapped); groups = {}
        for f in so.Faces(): groups.setdefault(color(f.wrapped) or cs or base, []).append(f)
        for c_, fs in groups.items(): add(cq.Compound.makeCompound(fs).wrapped, c_, n.Location)
    ex.Next()
w = vtk.vtkRenderWindow(); w.SetOffScreenRendering(1); w.SetSize(*WH); w.SetMultiSamples(8); w.AddRenderer(r)
cam = r.GetActiveCamera(); r.ResetCamera(); b = r.ComputeVisiblePropBounds(); c = [(b[0]+b[1])/2, (b[2]+b[3])/2, (b[4]+b[5])/2]
cam.SetFocalPoint(*c); cam.SetPosition(*[a+b_ for a, b_ in zip(c, VD)]); cam.SetViewUp(*UP); cam.SetViewAngle(24); r.ResetCameraClippingRange(); r.ResetCamera(); cam.Zoom(ZO)
lk = vtk.vtkLightKit(); lk.SetKeyLightIntensity(1.1); lk.AddLightsToRenderer(r)
if LIFT:                                                      # a lamp at the camera, so that black faces show their relief
    hl = vtk.vtkLight(); hl.SetLightTypeToHeadlight(); hl.SetIntensity(0.55); r.AddLight(hl)
w.Render(); f = vtk.vtkWindowToImageFilter(); f.SetInput(w); f.ReadFrontBufferOff(); f.Update()
o = vtk.vtkPNGWriter(); o.SetFileName(OUT); o.SetInputConnection(f.GetOutputPort()); o.Write(); print("ok", b)
if LIFT:                                                      # trim to the object
    from PIL import Image, ImageChops
    im = Image.open(OUT).convert("RGB"); b = ImageChops.difference(im, Image.new("RGB", im.size, im.getpixel((2, 2)))).getbbox(); m = 60; im.crop((max(0, b[0]-m), max(0, b[1]-m), min(im.width, b[2]+m), min(im.height, b[3]+m))).save(OUT)
