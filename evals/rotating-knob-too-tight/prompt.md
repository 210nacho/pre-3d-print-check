---
tags: [pre-3d-print-check]
max_turns: 40
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

Hola, quiero imprimir una cajita para un sensor con una perilla giratoria. Antes de gastar filamento revísame si va a funcionar.

- box.stl: la caja, abierta arriba
- lid.stl: la tapa, entra en la caja con una pestaña perimetral; la quiero removible por fricción (que se saque con la mano)
- knob.stl: la perilla, su eje pasa por el agujero de la tapa y tiene que girar libre

Los STL están exportados en posición armada. Armado: 1) meto el eje de la perilla por la tapa desde arriba, 2) pongo la tapa en la caja. No lleva tornillos.
Material PLA, impresora Bambu A1 (cama 256 x 256 x 256 mm), boquilla 0.4, Bambu Studio sin compensación de agujeros.

Input files: box.stl, lid.stl, knob.stl
