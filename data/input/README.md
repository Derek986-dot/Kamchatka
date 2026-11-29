# Входные данные Хабаровска

- `khabarovsk-streets-connected.geojson` — рабочая карта из 3 764 дорожных участков. Поля `name`, `direction`, `width_m` и `slope_pct`. Знак уклона задан по порядку точек линии. Ширина и уклон могут быть оценочными.
- `khabarovsk-signals-city.geojson` — 186 записей по 188 точкам OSM. Группировка по перекрёсткам предварительная. Для связи с будущими таблицами используется `object_id`.

Дороги и светофоры основаны на данных [© OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL.

Источники высот — [Copernicus DEM GLO-30](https://registry.opendata.aws/copernicus-dem/) и [Mapzen Terrain Tiles](https://registry.opendata.aws/terrain-tiles/).
