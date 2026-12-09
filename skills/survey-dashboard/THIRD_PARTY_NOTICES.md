# 第三方组件说明

本技能在 `assets/vendor/` 中打包了以下第三方库，构建 HTML 时原样内联进输出文件。下表信息均取自各文件自带的头部注释或文件内容，文件中没有写明的项目标为“未能确认”。各库的许可以其官方发布的许可文本为准。

| 文件 | 库名 | 版本 | 许可类型 | 版权方 |
|---|---|---|---|---|
| `echarts.min.js` | Apache ECharts | 5.4.3 | Apache-2.0 | 文件头只有 Apache 软件基金会（ASF）的许可声明，未写具体版权行 |
| `xlsx.full.min.js` | SheetJS（xlsx.js）社区版 | 0.18.5 | Apache-2.0（文件内未写明，依据该项目官方仓库的许可声明） | SheetJS（文件头写作“(C) 2013-present SheetJS”） |
| `tailwind.min.js` | Tailwind CSS（浏览器端运行版） | 3.4.17 | MIT | Tailwind Labs, Inc.（文件内未写明，依据该项目官方仓库的许可文本） |
| `fontawesome-all.min.css` | Font Awesome Free | 6.4.0 | 图标 CC BY 4.0，字体 SIL OFL 1.1，代码 MIT | Fonticons, Inc.（文件头写作“Copyright 2023 Fonticons, Inc.”） |
| `fa-solid-900.woff2` | Font Awesome 6 Free Solid 字体 | 6.4.0 | SIL OFL 1.1（依据同版本 CSS 文件头的字体许可说明） | Font Awesome（字体名称表写作“Copyright (c) Font Awesome”） |

## 依据说明

- ECharts：版本取自文件内的 `t.version="5.4.3"`，许可取自文件头的 Apache License 2.0 声明。
- SheetJS：版本取自文件内的 `e.version="0.18.5"`，版权取自文件头 `/*! xlsx.js (C) 2013-present SheetJS -- http://sheetjs.com */`。文件中没有写明许可类型。
- Tailwind CSS：文件没有头部注释。版本取自文件内的 `dh="3.4.17"`，许可取自文件内生成样式横幅的代码 `tailwindcss v${dh} | MIT License`。文件中没有版权方信息。
- Font Awesome：CSS 版本、许可和版权取自文件头。字体文件的版本和版权取自字体名称表（`Font Awesome 6 Free Solid-6.4.0`，`Copyright (c) Font Awesome`）。

## 打包库内嵌的其他组件

以下组件随上述压缩文件一起分发，信息同样取自文件内注释。

| 所在文件 | 组件 | 版本 | 许可类型 | 版权方 |
|---|---|---|---|---|
| `echarts.min.js` | ZRender | 5.4.4 | 未能确认（注释只给出许可文件链接） | Baidu Inc.（注释写作“Copyright (c) 2013, Baidu Inc.”） |
| `echarts.min.js` | TypeScript 运行时辅助代码（tslib） | 未能确认 | 注释附有完整许可文字，允许使用、复制、修改和分发，未写许可名称 | Microsoft Corporation |
| `xlsx.full.min.js` | cptable（代码页表） | 1.15.0 | 未能确认 | 未能确认 |
| `tailwind.min.js` | fill-range | 未能确认 | MIT | Jon Schlinkert |
| `tailwind.min.js` | is-number | 未能确认 | MIT | Jon Schlinkert |
| `tailwind.min.js` | to-regex-range | 未能确认 | MIT | Jon Schlinkert |
| `tailwind.min.js` | cssesc | 3.0.0 | 未能确认 | 未能确认（注释写作“by @mathias”） |

## 对第三方文件的修改

`fontawesome-all.min.css` 删除了一条品牌图标规则（图标码位 `\f1d5`，一个社交平台的品牌图标）。本技能只使用 solid 图标，品牌图标字体未打包，这条规则不影响任何功能。其余文件未作修改。
