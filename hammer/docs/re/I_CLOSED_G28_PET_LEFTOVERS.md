# G28: what the Particle Editor's port still lacked (2026-12-25)

pet_20261124.dll, particles_20261124.dll, animationsystem_20261124.dll. The descriptions are in PARTICLES.md ("Open Clip", "Named points").
Read again and corrected on 2026-12-25: see I_CLOSED_G32_PET_RECHECK.md.

## Closed

| Note | Read | Answer | Port |
| --- | --- | --- | --- |
| PARTICLES.md "[O] Not ported: Open Clip" | pet 0x1803edd10, 0x18001734b, 0x1800172a0, 0x180061f10, 0x180058690, 0x18005ba50; animationsystem 0x18007c020, 0x18006f3f0, 0x18007c3b0, 0x18038eee0, 0x18039a890, 0x180399090, 0x180398e90, 0x18007bc70, 0x1804ac9e0, 0x1800783a0 | a clip plays through the NM skeleton it shares with the model; without one the model stands still | `pet-open-clip.ts`, `pet-clip-pose.ts`, `ModelClip.cs` |
| PARTICLES.md "Named control points" [O]: the reports | particles 0x18038ad70, 0x1800a9b90, 0x18038cb70, 0x180381400, 0x18038bc80, 0x18038cc10, 0x180384860, 0x18038dea0, 0x18038ea70, 0x18038b390 | the inputs that read a named value report it; the last function's type counts | `cp-usage-system.ts` functionNamed, `cp-usage.ts` mergeNamed |
| same: the list, its values and editor | pet 0x180033a20, 0x1800f90d0, 0x180029fc0, 0x180063d20, 0x180038030, 0x18003d970, 0x18003e1e0, 0x18003ee40, 0x180335410 | after the numbered points; every refresh puts the default back | `pet-named-points.ts`, `NamedValueEditor.tsx` |
| same: the gizmo | pet 0x1800581a0, 0x180029a30, 0x18005a360, 0x18005ac70, 0x18005a630 | it moves only; it writes a vector or a transform | `PetCpGizmo.tsx` |
| same: files | pet 0x1800f7950, 0x1800f7ab0, 0x1800325b0, 0x180032bc0, 0x18002f130 | the name is the driver's point; the value is not kept | `pet-config.ts`, `pet-config-state.ts` |
| same: the simulation | pet 0x18002a3f0, 0x180059790; particles 0x180051180 | SetNamedValue at the start and on an edit | `pet-cp-attach.ts` |

Corrected on the way: "C_OP_SetVariable alone writes a named value" (`named-values.ts`, `named-store.ts`, PARTICLE_SIM.md): the Particle Editor does too.

## Not closed

- What a named point is bound to (the entry's +0x50, 0x18003ecc0) is written by its combo alone. CS2 declares nothing to bind to, so the combo has "None"
  only and the port keeps no path.
- Clips and named points have not been looked at in a browser, nor timed.
