# Карта Хабаровска

khabarovsk.geojson — единственный входной файл программы. В FeatureCollection линии LineString представляют дорожные участки, точки Point представляют записи светофоров.

Дорожные поля: name, direction, width_m, slope_pct. Уклон задан от первой точки линии к последней. Ширина и уклон могут быть оценочными. В osm_nodes лежат ID узлов по порядку вершин, null означает отсутствие однозначного соответствия OSM. turn_restrictions содержит ограничения OSM, все участники которых представлены в карте. Тип участника: 0 — узел, 1 — линия OSM.

У светофоров links связывает узлы и дорожные участки. timings присутствует там, где опубликованы замеры. Записи светофоров сгруппированы предварительно, а наблюдения действуют в условиях замера.

Дороги и светофоры основаны на данных [© OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL. Источники высот — [Copernicus DEM GLO-30](https://registry.opendata.aws/copernicus-dem/) и [Mapzen Terrain Tiles](https://registry.opendata.aws/terrain-tiles/).
