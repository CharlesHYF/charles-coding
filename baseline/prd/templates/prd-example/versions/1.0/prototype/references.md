# 参考产品
<!-- 做原型前按页面类型给出两到三个候选，使用者确认后填写；只借鉴结构与交互做法，不用对方的品牌、图标、图片与文案 -->

## 视觉参考
| 产品 | 来源 | 借用 |
| --- | --- | --- |
| 骨架默认主题 | 无：示例不针对具体品牌，沿用骨架的后台默认主题，用来演示格式 | 浅暖灰背景、白色卡片、细边框、12px 圆角 |

## 页面参考
| 原型页面 | 结构参考 | 借用 | 不借用及原因 |
| --- | --- | --- | --- |
| index.html | https://preview.pro.ant.design/dashboard/workplace Ant Design Pro 工作台 | 首屏是"我的待办"表格，下面是快速入口 | 不做动态与团队成员区块：1.0 没有协作功能 |
| pages/list.html | https://preview.pro.ant.design/list/table-list Ant Design Pro 查询表格 | 筛选条单独一张卡片放在表格上方，查询与重置跟在条件后面；表格标题行放批量操作与新建 | 不做列设置与密度切换：订单列表的列是固定的 |
| pages/dashboard.html | https://preview.pro.ant.design/dashboard/analysis Ant Design Pro 分析页 | 顶部四张指标卡带环比，下面两列图表 | 不做时间范围切换：看板固定看当月，见 Task-002 |
