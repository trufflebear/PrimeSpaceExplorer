# Architecture Decision Register

Status meanings: Agreed, Proposed, Deferred, Superseded.

| ID | Decision | Status | Notes |
|---|---|---|---|
| AD001 | PrimeSpaceExplorer is a locally hosted web application, accessed through a standard browser. | Agreed | Local computation and local data; no cloud service required for normal use. |
| AD002 | Atlas and Gazetteer are integrated views over shared services and data. | Agreed | They are not separate applications. |
| AD003 | Finite and unbounded mathematical scopes are supported. | Agreed | A viewport or executable query still needs an operational boundary/stopping condition. |
| AD004 | Users supply their own computing resources. | Agreed | No arbitrary default time, dataset-size or result-count ceilings. Optional user limits are allowed. |
| AD005 | Shared selection state links views. | Proposed | First release needs selection within the Landscape and an inspector. |
| AD006 | Multiple independently managed datasets are supported. | Proposed | Avoid implementing full dataset management before it is needed. |
| AD007 | Experiments are persistent, reproducible objects. | Proposed | First release saves Landscape view configurations. |
| AD008 | Integer Landscape is a first-class Atlas component and first implementation priority. | Agreed | Consecutive integers in cells, multiple aligned property bands, structural encodings. |
| AD009 | Mathematical core is independent of UI and storage. | Agreed | No Streamlit/Plotly imports in core. |
| AD010 | Initial UI/renderer choices are Streamlit and a renderer selected after a small spike. | Proposed | Plotly is a candidate, not a foregone conclusion for dense cell grids. |

## Open decisions

1. Final rendering technology for dense interactive cell grids.
2. Exact visual grammar for factorisation fingerprints.
3. Whether initial persistence is JSON files, SQLite, or a small combination.
4. Packaging/distribution method for non-developer users.
5. Whether the first release uses a fixed-width grid or a responsive column count.
