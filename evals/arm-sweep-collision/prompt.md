---
tags: [pre-3d-print-check]
max_turns: 40
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

Diseñé un brazo que gira sobre un pasador metálico de Ø5 mm (ya lo tengo, medido 5.00). frame.stl es la base con dos orejas, arm.stl es el brazo y pin.stl es el pasador (es de metal, no se imprime).
Están exportados en posición armada; el eje del pasador es paralelo a X y pasa por (0, 0, 30). El brazo parte horizontal apuntando hacia -Y y tiene que poder bajar libre 90° hasta quedar vertical apuntando hacia abajo. El pasador va fijo y ajustado en las orejas y el brazo gira libre sobre él.
PLA, Bambu P1S (cama 256 x 256 x 256 mm), boquilla 0.4, sin compensación de agujeros. ¿Funciona antes de imprimir?

Input files: frame.stl, arm.stl, pin.stl
