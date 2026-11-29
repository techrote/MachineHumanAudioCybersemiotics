# Bespoke native projects

Native project generation uses the actual `ModularSynth`/`ModuleContainer`/
`VSTPlugin` `.bsk` serializers. The implemented instrument patch contains a
native playable keyboard and note cable, the plugin module and stereo output.
The effect patch contains native stereo input, the plugin and stereo output.
Both paths have explicit topology, parameter and actual processing witnesses.

A completed native Windows case has not yet produced an accepted project for
this collection. Campaign 005 built Bespoke successfully, then application
launches crashed before the completed native-start receipt. Original failure
evidence is retained in [campaign-005](../../reports/evidence/campaign-005/bespoke-windows/).
Linux builds and application startup passed, but no eligible Linux MHAC
distribution is admitted. A JSON layout recipe or an upstream example project
is not presented as a generated MHAC `.bsk`.

When a local common-runner SAVE phase succeeds, its `audition.bsk` refers to the
exact verified local plugin extraction. Fresh restoration and audio comparison
still determine qualification. Preserve the original project and use a copy
for creative exploration. Opening the project through an unmodified stock
application and listening on the owner's physical setup remain separate tasks.
