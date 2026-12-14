# drawio 编写规范

> 对外的图：`.drawio` 是可编辑的源文件，PNG 是给人看的产物。编写约定改编自 drawio-skill（MIT），只保留手写 XML 与在线导出需要的部分。

## 流程
1. 确定图类型、读者与范围；一张图只回答一个问题
2. 先在纸面或脑中排网格：节点分行分列，主流程走一条直线，分支与异常放侧边
3. 写 XML，坐标与尺寸取 10 的倍数
4. `validate_drawio.py` 结构校验
5. `export_png.mjs` 在线渲染导出，打开 PNG 自查，按"常见问题"修，最多两轮
6. 交付 `.drawio` + `.png`，并给出在线编辑链接（`export_png.mjs --url`）

## 文件骨架
```xml
<?xml version="1.0" encoding="UTF-8"?>
<mxfile host="drawio">
  <diagram name="团队流程">
    <mxGraphModel grid="1" gridSize="10" background="#ffffff">
      <root>
        <mxCell id="0" />
        <mxCell id="1" parent="0" />
      </root>
    </mxGraphModel>
  </diagram>
</mxfile>
```

- `id="0"` 与 `id="1"`（`parent="0"`）是必需的根单元格
- 用户图形的 id 用有含义的英文短名（`lead`、`captain`、`pr-check`），不用 0、1
- 每个文字单元格的 style 带 `html=1;whiteSpace=wrap;`
- 标签换行用 `&#xa;`；属性值里的 `& < > "` 转义为 `&amp; &lt; &gt; &quot;`
- XML 注释里不能出现两个连续的连字符，否则 draw.io 解析失败
- 不写压缩格式的 diagram，保持 XML 明文，便于 diff 与评审

## 图形
| 用途 | style |
| --- | --- |
| 模块、服务、步骤 | `rounded=1;whiteSpace=wrap;html=1;` |
| 开始、结束 | `ellipse;whiteSpace=wrap;html=1;` |
| 判断 | `rhombus;whiteSpace=wrap;html=1;` |
| 数据库 | `shape=cylinder3;whiteSpace=wrap;html=1;boundedLbl=1;size=10;` |
| 分组（带标题栏） | `swimlane;startSize=30;html=1;` |
| 纯文字说明 | `text;html=1;align=left;verticalAlign=middle;` |

- 分组内的图形 `parent` 写分组的 id，坐标相对分组左上角
- 品牌图标（云厂商、Kubernetes 等）不猜 `shape=mxgraph.*` 名字，猜错会渲染成空白；用普通圆角矩形加文字

## 连线
```xml
<mxCell id="e-lead-captain" value="分派" style="edgeStyle=orthogonalEdgeStyle;rounded=1;orthogonalLoop=1;jettySize=auto;html=1;endArrow=block;endSize=8;" edge="1" parent="1" source="lead" target="captain">
  <mxGeometry relative="1" as="geometry" />
</mxCell>
```

- **每条连线必须展开写 `<mxGeometry relative="1" as="geometry" />`**，自闭合的连线不渲染
- 主流程连线带 `rounded=1;orthogonalLoop=1;jettySize=auto;endArrow=block;endSize=8;`
- 一个图形有 2 条以上连线时，显式写出入点，避免线叠在一起：

| 位置 | exitX / entryX | exitY / entryY |
| --- | --- | --- |
| 上中 | 0.5 | 0 |
| 下中 | 0.5 | 1 |
| 左中 | 0 | 0.5 |
| 右中 | 1 | 0.5 |
| 同一边 3 条 | 0.25 / 0.5 / 0.75 | 同上 |

- 需要绕开图形时加拐点：`<Array as="points"><mxPoint x="500" y="50" /></Array>` 放在 mxGeometry 内
- 最后一段直线至少 20 像素，否则箭头压在拐点上
- 上下对齐的两个图形中心 x 必须一致，差 1-2 像素就会画出 S 形弯

## 配色
| 角色 | fillColor | strokeColor |
| --- | --- | --- |
| 人、入口 | `#dae8fc` | `#6c8ebf` |
| 执行步骤、服务 | `#d5e8d4` | `#82b366` |
| 判断、等待 | `#fff2cc` | `#d6b656` |
| 平台、网关、外部系统 | `#ffe6cc` | `#d79b00` |
| 失败、停下、回滚 | `#f8cecc` | `#b85450` |
| 中性说明 | `#f5f5f5` | `#666666` |
| 校验、安全 | `#e1d5e7` | `#9673a6` |

- 用到 3 种及以上颜色时加图例，图例只列图中实际出现的角色，放在不挡图的角落
- 字号：标题 16，节点 13，连线标签 12

## 布局
| 节点数 | 水平间距 | 垂直间距 |
| --- | --- | --- |
| 5 个以内 | 200 | 150 |
| 6-10 个 | 280 | 200 |
| 10 个以上 | 350 | 250 |

- 行与列之间留约 80 像素的走线通道，不在通道里放图形
- 枢纽节点放中间，连线向外辐射
- 层级图只在相邻两层之间连线；跨多层的线走外侧通道
- 超过约 15 个节点就拆成多页（多个 `<diagram>`）或多张图，不硬塞

## 判断分支
- 菱形的出线朝外：左顶点向左、右顶点向右、下顶点向下
- 两个分支都在菱形下方时，不用直角线：从菱形左下、右下边中点（`exitX=0.25;exitY=0.75` 与 `exitX=0.75;exitY=0.75`）各画一条 `edgeStyle=none` 的直线到目标上中
- 连线标签只放"是 / 否"这类短词；长标签用 `<mxPoint as="offset" x=".." y=".." />` 挪到空白处

## 常见问题
| 现象 | 修法 |
| --- | --- |
| 连线穿过无关图形 | 移动图形或加拐点，让线走通道 |
| 多条线叠在同一边 | 按上表分配出入点 |
| 箭头压在拐点上 | 拉大间距或加拐点，保证末段 >= 20 像素 |
| 文字被线穿过 | 标签挪到线旁空白处，或缩短标签 |
| 标签被截断 | 加大图形宽度或换行 |
| 导出报"标签未在渲染结果中出现" | 检查转义与 html 标签，常见于未转义的 `&` 与 `<` |
| 导出超时 | 网络不通或 XML 无法解析，先跑 `validate_drawio.py` |
