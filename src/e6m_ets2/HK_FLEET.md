# Hong Kong bus conversion coverage

The conversion queue covers player vehicles across Hong Kong operators. Source
packages and game models stay local. Shared body variants can reuse geometry,
but wheelbases, drive layouts, liveries and destination equipment need review.

| Bus type | Local source examples | ETS2 status |
| --- | --- | --- |
| Modern diesel double-decker | ADL Enviro500 MMC E6M and ATENU, Volvo B8L V6B | Packaged for Coach Mode. All three await in-game verification. |
| Other modern and retired double-deckers | Enviro500 ATE, ATEE, LWB and NWST variants, Volvo Wright, Dennis Dragon, Volvo Olympian, Neoplan Centroliner | OMSI player packages are present. Each family needs its own geometry, chassis and driving checks. |
| Diesel single-decker | Scania K230UB ASB and ASC, Enviro200 AAU, YoungMan JNP6120GR | ASB is packaged for the first two-axle Coach Mode test. The remaining buses need conversion. |
| Public light bus | Toyota Coaster Series 3–6 and Series 7, including red minibus and AMS variants | Local geometry is present. The checked Coaster packages have no player `.bus` definitions. They need an ETS2 cockpit, wheel setup and driving definitions. |
| Electric buses | Local KMB and LWB BYD AI configurations | Audit body and cockpit completeness first. Additional electric single- and double-decker families need source models. |
| Airport, tourist and cross-boundary coaches | Airport-branded Enviro500 variants in the local fleet | Airport double-deckers need variant review. Dedicated coach models still need to be sourced. |

The scan covers the installed OMSI 2 library. It does not establish a complete
historical Hong Kong roster or confirm the quality of any source mesh. See the
[build guide](README.md) to generate the local inventory.
