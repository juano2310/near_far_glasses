#!/usr/bin/env python3
"""Shaded view of ../dock.step. Writes ../preview/dock_3d.png. Needs cadquery with VTK; run under xvfb-run if there is no display."""
import pathlib, sys
import cadquery as cq, vtk
ROOT = pathlib.Path(__file__).resolve().parent.parent
from OCP.STEPCAFControl import STEPCAFControl_Reader
from OCP.TDocStd import TDocStd_Document
from OCP.TCollection import TCollection_ExtendedString
from OCP.XCAFDoc import XCAFDoc_DocumentTool, XCAFDoc_ColorSurf, XCAFDoc_ColorGen
from OCP.XCAFPrs import XCAFPrs_DocumentExplorer, XCAFPrs_DocumentExplorerFlags_OnlyLeafNodes
from OCP.Quantity import Quantity_Color
from OCP.TopLoc import TopLoc_Location
doc = TDocStd_Document(TCollection_ExtendedString("x")); rd = STEPCAFControl_Reader(); rd.SetColorMode(True); rd.ReadFile(str(ROOT/"dock.step")); rd.Transfer(doc)
ct = XCAFDoc_DocumentTool.ColorTool_s(doc.Main())
def color(sh):
    q = Quantity_Color()
    for k in (XCAFDoc_ColorSurf, XCAFDoc_ColorGen):
        if ct.GetColor(sh, k, q): return (q.Red(), q.Green(), q.Blue())
r = vtk.vtkRenderer(); r.SetBackground(0.16, 0.16, 0.155)
def add(shape, col, loc):
    s = cq.Shape.cast(shape); pd = s.moved(cq.Location(loc)).toVtkPolyData(0.02, 0.2, True)
    m = vtk.vtkPolyDataMapper(); m.SetInputData(pd); m.ScalarVisibilityOff(); t = vtk.vtkActor(); t.SetMapper(m); p = t.GetProperty()
    if col[1] > col[0]*1.3 and col[1] > col[2]*1.2: col = (0.05, 0.05, 0.045)      # KiCad green -> black mask
    p.SetColor(*col); p.SetAmbient(0.25); p.SetDiffuse(0.8); p.SetSpecular(0.3); p.SetSpecularPower(25); r.AddActor(t)
ex = XCAFPrs_DocumentExplorer(doc, XCAFPrs_DocumentExplorerFlags_OnlyLeafNodes)
from OCP.XCAFDoc import XCAFDoc_ShapeTool
while ex.More():
    n = ex.Current(); sh = XCAFDoc_ShapeTool.GetShape_s(n.RefLabel); base = color(sh) or (0.75, 0.75, 0.73)
    for so in cq.Shape.cast(sh).Solids() or [cq.Shape.cast(sh)]:
        cs = color(so.wrapped); groups = {}
        for f in so.Faces(): groups.setdefault(color(f.wrapped) or cs or base, []).append(f)
        for c_, fs in groups.items(): add(cq.Compound.makeCompound(fs).wrapped, c_, n.Location)
    ex.Next()
w = vtk.vtkRenderWindow(); w.SetOffScreenRendering(1); w.SetSize(1400, 1000); w.SetMultiSamples(8); w.AddRenderer(r)
cam = r.GetActiveCamera(); r.ResetCamera(); b = r.ComputeVisiblePropBounds(); c = [(b[0]+b[1])/2, (b[2]+b[3])/2, (b[4]+b[5])/2]
cam.SetFocalPoint(*c); cam.SetPosition(c[0]+22, c[1]-34, c[2]+30); cam.SetViewUp(0, 0, 1); cam.SetViewAngle(24); r.ResetCameraClippingRange(); r.ResetCamera(); cam.Zoom(1.05)
lk = vtk.vtkLightKit(); lk.SetKeyLightIntensity(1.1); lk.AddLightsToRenderer(r)
w.Render(); f = vtk.vtkWindowToImageFilter(); f.SetInput(w); f.ReadFrontBufferOff(); f.Update()
o = vtk.vtkPNGWriter(); o.SetFileName(str(ROOT/"preview/dock_3d.png")); o.SetInputConnection(f.GetOutputPort()); o.Write(); print("ok", b)
