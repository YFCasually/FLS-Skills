# 参数结构 v1

`参数/元素.json`：顶层包含`schema_version: 1`、`image`、`scope`、`elements`。`image`有`width_px`、`height_px`、`scale`（未知为null）、`scale_basis`。`scope`说明此次范围。`elements`中每项有唯一`id`、`name`、`state`、`coordinate_space`、`geometry`、`typography`、`appearance`、`constraints`、`interaction`。

geometry等字段按属性记录值及证据：`{"value": [16, 54, 24, 24], "unit": "pt", "basis": "fitted", "evidence": "由资源画布与截图图形位置对齐推导"}`。basis只允许`measured`、`fitted`、`recommended`、`unknown`。未知值为null并解释原因。不适用的属性组用`{"not_applicable": "原因"}`。

geometry示例字段：`layout_rect`、`ink_rect`、`alpha_bbox`。typography按需含font_family、font_size、font_weight、line_height、color。appearance含填充/圆角/边框/阴影等；constraints和interaction也用同类属性记录。每项同时记录原始px与换算pt或说明缺失换算依据；不能把墨迹框当作布局框。

`元素.csv`固定列：`id,name,state,coordinate_space,geometry,typography,appearance,constraints,interaction`，除前4列外每格为JSON对象，必须与元素JSON一一相等。

`元素.md`从同一数据生成可读逐元素表，至少含所有编号与完整属性；不要另手工维护一组不同数值。

`参数/资源映射.json`为列表；每项含`name`、`action`（reuse/new/system/not_used）、`files`。本地资源文件列表中每项有`path`（交付内相对路径）、`sha256`、`scale`、`width_px`、`height_px`；没有独立文件的系统符号可为空并记录来源。用附加字段记录source_name/source_hash、alpha_bbox、说明等。
