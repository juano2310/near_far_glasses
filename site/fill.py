#!/usr/bin/env python3
"""Puts the project's numbers into rev-a.html (between the comment markers). Text is written here once."""
import re, pathlib
P = pathlib.Path(__file__).resolve().parent / 'rev-a.html'
li = lambda *a: ''.join(f'<li>{x}</li>' for x in a)
fill = {}
fill['CAPS_BOARD'] = li('CORE 29.0 x 10.4 mm, 6 layers', 'FRONT flex, 2 layers, 0.12 mm', 'DOCK 25 x 15 mm, USB-C')
fill['CAPS_BODY'] = li('144.6 mm wide, 8.6 mm deep', '62.6 g complete, calculated', 'fits a 300 mm print bed')
fill['CAPS_SOFT'] = li('60 eye pictures a second', '918 kB image, two slots', 'USB and Bluetooth')
fill['NUMS'] = ''.join(f'<div><b>{n}</b><p>{t}</p></div>' for n, t in [
    ('94.6<small> %</small>', 'of settled looks are in focus, within 0.25 D. The rule from the parts list reaches 82.6 %.'),
    ('0.46<small> / min</small>', 'wrong refocuses. The rule from the parts list makes 3.10.'),
    ('0.07<small> D</small>', 'eye distance error after five calibration looks, even with the glasses slipped by 1 mm.')])
fill['CHART_NOTE'] = 'Lens power over 24 seconds of a simulated wearer, a stretch chosen because the two differ. The numbers above cover all 48 minutes and 12 wearers, with a slider of 4.5 mm/s. Both runs use the same eye tracker, which flatters the parts list.'
fill['EYES'] = ('<figure class="rd-plate" style="margin:0"><img src="img/eyes.png" alt="Two simulated infrared eye pictures. A cross marks the pupil that the firmware found in each."><figcaption class="rd-plate__cap"><span>Simulated eyes</span><b>Pupil found by the firmware</b></figcaption></figure>'
    '<dl class="rd-spec" style="border-top:1px solid var(--rd-line)">' + ''.join(f'<div><dt>{a}</dt><dd>{b}</dd></div>' for a, b in [
        ('Pupil found', '98.8 % of pictures'), ('Wrong place', '0.74 % of pictures'), ('Centre error', '0.36 px rms'), ('New look seen', 'after 42 ms'), ('Blink seen', 'after 63 ms'), ('Time to focus', '0.50 s median, 4.5 mm/s slider'), ('Slow slider', '0.87 s at 1.25 mm/s')]) + '</dl>')
rows = [
    ('Two 3.3 V regulators tied together across the bridge', 'They would fight each other. Now one processor and one regulator, and only the battery crosses, through a fuse.', 'Datasheet'),
    ('Two XIAO boards with OV2640 cameras', 'Not enough pins, 15 mm thick, and that camera is discontinued there. Now one 7 mm chip and two 5 mm cameras.', 'Datasheet'),
    ('Far vision never reaches zero', 'The distance formula stops at 0.4 D, so the far wall stays blurred. Now it goes to 0.', 'Calculated'),
    ('Blending phone and wall', 'Averaging the two sensors gives a focus that is wrong for both. Now it decides which object you look at.', 'Simulated'),
    ('Infrared LEDs beside the camera', 'You lose the reflection when you look inwards. The LEDs now sit on the nose side.', 'Simulated'),
    ('Glasses that slip', 'The usual trick does not cancel slip for a camera at this angle. A 3D eye model now does.', 'Simulated'),
    ('LEDs that stay on after a crash', 'A stuck pin now turns them off in about 1.3 ms, in hardware.', 'Simulated'),
    ('Slider speed', 'With the usual 20:1 gearbox, far to near takes about 2.4 s. A screw with twice the pitch halves that. Measure before you print.', 'Calculated')]
fill['CHANGES'] = ''.join(f'<div class="chg"><span class="rd-label n">{i:02d}</span><p class="rd-row-text">{a}</p><p class="w">{b}</p><span class="rd-label h">{c}</span></div>' for i, (a, b, c) in enumerate(rows, 1))
steps = [
    ('Buy one camera and two sliders', 'The camera must have a plug, not a flat cable, or the flex does not fit it. The slider that moves faster goes in.'),
    ('Order the boards', 'CORE and DOCK first, the flex once the camera plug is confirmed. Bring CORE up alone on a bench supply.'),
    ('Prove both cameras on one port', 'This is the riskiest idea in the firmware. The command cam shows whether it works.'),
    ('Measure the infrared', 'A photodiode at eye distance, before anyone looks into it. Stop above 2 mW/cm2.'),
    ('Track the dummy eyes', 'The printed jig holds two eyes at known distances. No person needed.'),
    ('Print the frame, fit dummy lenses', 'Test the sliders and homing with flat plates.'),
    ('Order the lens plates last', 'Machined acrylic, one part used four times. They cost the most and depend on everything before them.')]
fill['STEPS'] = ''.join(f'<li><div><b class="rd-row-text">{a}</b><p>{b}</p></div></li>' for a, b in steps)
fill['LIMITS'] = ''.join(f'<div><dt>{a}</dt><dd>{b}</dd></div>' for a, b in [
    ('Side vision', 'Sharp within about 12 degrees of the lens centre. Further out it blurs, so the head turns with the eyes.'),
    ('Speed', '1.2 to 2.4 s from far to near with a geared slider, calculated. Nobody has measured one yet.'),
    ('Weight', '62.6 g, mostly on the nose. Fine for a demo, not for a day.'),
    ('Battery', 'About 1 h 40 min with everything running.'),
    ('Faces', 'Pupil distance 60 to 66 mm. Wider or narrower needs a new flex.')])
bd = pathlib.Path(__file__).resolve().parent / 'boards.html'
fill['BOARDS'] = bd.read_text() if bd.exists() else ''
s = P.read_text()
for k, v in fill.items():
    s, n = re.subn(rf'<!--{k}-->(?:.*?<!--/{k}-->)?', lambda m: f'<!--{k}-->{v}<!--/{k}-->', s, flags=re.S)
    assert n == 1, k
P.write_text(s); print('filled', len(s))
