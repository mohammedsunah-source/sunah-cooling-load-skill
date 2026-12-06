# CAD extraction checks

File: units ($INSUNITS), layers, model space vs blocks, entities INSERT/LINE/LWPOLYLINE/POLYLINE/ARC/CIRCLE/TEXT/MTEXT/DIMENSION, duplicates/overlaps, scale from dimensions.

Rooms: closed boundaries -> area (shoelace); match room names from TEXT/MTEXT inside the boundary; if an area label exists, compare with measured area and flag differences >5%. Classify (habitable, service, corridor, bath, kitchen); group into apartment/zone/floor; detect typical floors.

Windows/doors: only with geometric or layer/block evidence (layer names like WINDOW/GLAZ/نافذة, block names, sill/head text). Orientation from north arrow or user-given north; otherwise Unverified. Link each opening to the room it serves; glazing ratio only when wall area is known.

Verification output: table of area, source (measured / text), status (confirmed / unconfirmed). Never turn drawing text into geometry without checking context; never invent a boundary for an open polyline.
