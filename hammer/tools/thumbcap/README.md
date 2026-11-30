# thumbcap: capture and comparison scripts for the lit material thumbnails

Scripts used to read RenderDoc captures of Hammer's thumbnail render (taken in cubehost only, never on cs2.exe) and
to compare the browser's render against them. The method, the safety rules and what each script does are in
docs/re/LIT_THUMBNAILS.md §3–4. The scripts keep the scratch paths of the session that wrote them; set the paths
before reuse. The capture files themselves (26 .rdc, 400 MB) are not in git.

- `rdc_*.py`: qrenderdoc `--python` scripts (inputs from RDC_IN / RDC_OUT / RDC_EVENTS); each ends with `os._exit(0)`.
- `serial.sh`: runs qrenderdoc jobs one at a time.
- `rcapall2.js` + `capjobs.json`: renders every captured material at its capture's clocks in the page.
- `cmpfin.mjs`, `rmsbase.mjs`, `rms.mjs`, `postrms*.mjs`: RMS against captured frames and the base references.
- `cdp.mjs`, `cdp2.mjs`: drive headless Edge over CDP.
