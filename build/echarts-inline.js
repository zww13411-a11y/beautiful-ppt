// beautiful-ppt — ECharts tree-shaken build
// Only includes chart types and components actually used by scaffold.py
// BarChart, LineChart, PieChart + Grid, Tooltip, Title, Legend + CanvasRenderer

import * as echarts from 'echarts/core';
import { BarChart, LineChart, PieChart } from 'echarts/charts';
import {
  GridComponent,
  TooltipComponent,
  TitleComponent,
  LegendComponent,
  DatasetComponent
} from 'echarts/components';
import { CanvasRenderer } from 'echarts/renderers';

echarts.use([
  BarChart, LineChart, PieChart,
  GridComponent, TooltipComponent,
  TitleComponent, LegendComponent,
  DatasetComponent,
  CanvasRenderer
]);

window.echarts = echarts;
