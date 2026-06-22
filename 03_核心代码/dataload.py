import bisect
import copy
import os
from pathlib import Path
from typing import List, Tuple

import numpy as np
import pandas as pd
import torch
from torch_geometric.data import Data, Dataset
from project_config import PROJECT_ROOT, get_config_value, load_yaml_config


# ==================== 统一配置区 ====================
DATA_DIR = PROJECT_ROOT / 'data' / 'shenyang'
DATASET_ROOT = str(DATA_DIR)
DATA_LOAD_CONFIG = load_yaml_config('dataload_config.yaml')

POI_RAW_DIR = DATA_DIR / 'POI graph' / 'raw'
IMAGE_RAW_DIR = DATA_DIR / 'Image graph' / 'raw'

NODE_FEATURES_FILE = 'node_features.txt'
EDGES_FILE = 'edges.txt'
GRAPH_INDICATOR_FILE = 'graph_indicator.txt'
GRAPH_LABELS_FILE = 'graph_labels.txt'

def _path_from_env(env_name: str, default_path: Path) -> Path:
    return Path(os.getenv(env_name, str(default_path)))


STREET_EDGE_CSV = _path_from_env('MGNN_STREET_EDGE_CSV', DATA_DIR / 'shenyang_edge.csv')
STREET_FEATURE_CSV = _path_from_env('MGNN_STREET_FEATURE_CSV', DATA_DIR / 'shenyang_feature.csv')
STREET_TRAIN_CSV = _path_from_env('MGNN_STREET_TRAIN_CSV', DATA_DIR / 'shenyang_train.csv')
STREET_TEST_CSV = _path_from_env('MGNN_STREET_TEST_CSV', DATA_DIR / 'shenyang_test.csv')
STREET_TARGET_COLUMN_INDEX = int(
    os.getenv(
        'MGNN_STREET_TARGET_COLUMN_INDEX',
        str(get_config_value(DATA_LOAD_CONFIG, 'street_target_column_index', 0)),
    )
)


def _torch_load(path: Path):
    try:
        return torch.load(path, map_location='cpu', weights_only=False)
    except TypeError:
        return torch.load(path, map_location='cpu')


class ShardedTxtGraphDataset(Dataset):
    FEATURE_CHUNK_ROWS = 200_000
    EDGE_CHUNK_ROWS = 1_000_000

    def __init__(
        self,
        root=DATASET_ROOT,
        filepath=None,
        name='Graph',
        shard_graph_size=64,
        shard_node_budget=500_000,
        use_edge_attr=True,
        transform=None,
        pre_transform=None,
        pre_filter=None,
    ):
        self.name = name
        self.root = root
        self.filepath = str(filepath)
        self.filepath_path = Path(filepath)
        self.use_edge_attr = use_edge_attr
        self.shard_graph_size = shard_graph_size
        self.shard_node_budget = shard_node_budget
        self.pre_transform = pre_transform
        self.pre_filter = pre_filter

        self._meta = None
        self._num_graphs = 0
        self._feature_dim = 0
        self._shard_files = []
        self._shard_ranges: List[Tuple[int, int]] = []
        self._shard_end_indices: List[int] = []
        self._cached_shard_idx = None
        self._cached_shard_data = None

        super().__init__(root, transform, pre_transform, pre_filter)

        self._load_meta()
        if not self._all_shards_exist():
            self.process()
            self._load_meta()

    @property
    def raw_dir(self):
        return self.filepath

    @property
    def processed_dir(self):
        return os.path.join(self.root, self.name)

    @property
    def raw_file_names(self) -> List[str]:
        return [
            NODE_FEATURES_FILE,
            EDGES_FILE,
            GRAPH_INDICATOR_FILE,
            GRAPH_LABELS_FILE,
        ]

    @property
    def processed_file_names(self) -> List[str]:
        return ['meta.pt']

    def download(self):
        pass

    def len(self) -> int:
        return self._num_graphs

    def get(self, idx):
        if idx < 0 or idx >= self._num_graphs:
            raise IndexError(f'图索引越界: idx={idx}, 总图数={self._num_graphs}')

        shard_idx = bisect.bisect_right(self._shard_end_indices, idx)
        if shard_idx >= len(self._shard_ranges):
            raise IndexError(f'无法定位图索引 {idx} 对应的 shard')

        if self._cached_shard_idx != shard_idx:
            shard_path = Path(self.processed_dir) / self._shard_files[shard_idx]
            self._cached_shard_data = _torch_load(shard_path)
            self._cached_shard_idx = shard_idx

        start_idx, _ = self._shard_ranges[shard_idx]
        local_idx = idx - start_idx
        return copy.copy(self._cached_shard_data[local_idx])

    def process(self):
        if self.pre_filter is not None or self.pre_transform is not None:
            raise NotImplementedError('ShardedTxtGraphDataset 暂不支持 pre_filter / pre_transform')

        os.makedirs(self.processed_dir, exist_ok=True)
        self._clear_processed_cache()

        graph_node_counts = self._load_graph_node_counts()
        graph_labels = self._load_graph_labels()
        if len(graph_node_counts) != len(graph_labels):
            raise ValueError(
                f'graph_indicator 图数({len(graph_node_counts)})与 graph_labels 图数({len(graph_labels)})不一致'
            )

        feature_dim = self._infer_feature_dim()
        node_slices = np.concatenate(([0], np.cumsum(graph_node_counts, dtype=np.int64)))
        graph_edge_counts = self._scan_edge_counts(node_slices)
        shard_ranges = self._build_shard_ranges(graph_node_counts)
        shard_files = self._write_shards(
            graph_node_counts=graph_node_counts,
            graph_edge_counts=graph_edge_counts,
            graph_labels=graph_labels,
            node_slices=node_slices,
            feature_dim=feature_dim,
            shard_ranges=shard_ranges,
        )

        meta = {
            'version': 2,
            'name': self.name,
            'num_graphs': int(len(graph_node_counts)),
            'feature_dim': int(feature_dim),
            'shard_files': shard_files,
            'shard_ranges': shard_ranges,
            'graph_node_counts': graph_node_counts.tolist(),
            'graph_edge_counts': graph_edge_counts.tolist(),
        }
        torch.save(meta, self.meta_path)

    @property
    def meta_path(self) -> Path:
        return Path(self.processed_dir) / 'meta.pt'

    def _load_meta(self):
        if not self.meta_path.exists():
            return

        self._meta = _torch_load(self.meta_path)
        self._num_graphs = int(self._meta['num_graphs'])
        self._feature_dim = int(self._meta['feature_dim'])
        self._shard_files = list(self._meta['shard_files'])
        self._shard_ranges = [tuple(item) for item in self._meta['shard_ranges']]
        self._shard_end_indices = [end for _, end in self._shard_ranges]
        self._cached_shard_idx = None
        self._cached_shard_data = None

    def _all_shards_exist(self) -> bool:
        if not self._shard_files:
            return False
        return all((Path(self.processed_dir) / shard_name).exists() for shard_name in self._shard_files)

    def _clear_processed_cache(self):
        processed_dir = Path(self.processed_dir)
        for pattern in ('meta.pt', 'shard_*.pt', 'data.pt'):
            for path in processed_dir.glob(pattern):
                path.unlink()

    def _load_graph_node_counts(self) -> np.ndarray:
        graph_indicator_path = self.filepath_path / GRAPH_INDICATOR_FILE
        graph_indicator = pd.read_csv(graph_indicator_path, header=None).iloc[:, 0].to_numpy(dtype=np.int64)
        if graph_indicator.size == 0:
            raise ValueError(f'{graph_indicator_path} 为空，无法构建图数据')
        if graph_indicator.min() < 0:
            raise ValueError('graph_indicator.txt 中存在负图索引')

        num_graphs = int(graph_indicator.max()) + 1
        unique_graph_ids = np.unique(graph_indicator)
        expected_graph_ids = np.arange(num_graphs, dtype=np.int64)
        if not np.array_equal(unique_graph_ids, expected_graph_ids):
            raise ValueError('graph_indicator.txt 的图编号必须是从 0 开始的连续整数')

        graph_node_counts = np.bincount(graph_indicator, minlength=num_graphs).astype(np.int64)
        del graph_indicator
        return graph_node_counts

    def _load_graph_labels(self) -> np.ndarray:
        graph_labels_path  = self.filepath_path / GRAPH_LABELS_FILE
        graph_labels = pd.read_csv(graph_labels_path, header=None).iloc[:, 0].to_numpy(dtype=np.float32)
        return graph_labels

    def _infer_feature_dim(self) -> int:
        node_features_path = self.filepath_path / NODE_FEATURES_FILE
        first_row = pd.read_csv(node_features_path, header=None, nrows=1)
        if first_row.empty:
            raise ValueError(f'{node_features_path} 为空，无法推断特征维度')
        return int(first_row.shape[1])

    def _scan_edge_counts(self, node_slices: np.ndarray) -> np.ndarray:
        edges_path = self.filepath_path / EDGES_FILE
        node_limits = node_slices[1:]
        num_graphs = len(node_limits)
        edge_counts = np.zeros(num_graphs, dtype=np.int64)
        previous_graph = -1

        for chunk in pd.read_csv(edges_path, header=None, chunksize=self.EDGE_CHUNK_ROWS):
            edge_array = chunk.to_numpy(dtype=np.int64, copy=False)
            if edge_array.size == 0:
                continue

            src_graph = np.searchsorted(node_limits, edge_array[:, 0], side='right')
            dst_graph = np.searchsorted(node_limits, edge_array[:, 1], side='right')

            if np.any(src_graph >= num_graphs) or np.any(dst_graph >= num_graphs):
                raise ValueError('edges.txt 中存在超出节点范围的边索引')
            if np.any(src_graph != dst_graph):
                raise ValueError('edges.txt 中发现跨图边，无法按图分片缓存')
            if previous_graph > src_graph[0] or np.any(src_graph[:-1] > src_graph[1:]):
                raise ValueError('edges.txt 中的边没有按图顺序分组，无法顺序切分 shard')

            edge_counts += np.bincount(src_graph, minlength=num_graphs)
            previous_graph = int(src_graph[-1])

        return edge_counts

    def _build_shard_ranges(self, graph_node_counts: np.ndarray) -> List[Tuple[int, int]]:
        shard_ranges: List[Tuple[int, int]] = []
        shard_start = 0
        shard_nodes = 0

        for graph_idx, node_count in enumerate(graph_node_counts):
            node_count = int(node_count)
            graphs_in_shard = graph_idx - shard_start
            exceeds_graph_limit = graphs_in_shard >= self.shard_graph_size
            exceeds_node_limit = shard_nodes + node_count > self.shard_node_budget

            if shard_start < graph_idx and (exceeds_graph_limit or exceeds_node_limit):
                shard_ranges.append((shard_start, graph_idx))
                shard_start = graph_idx
                shard_nodes = 0

            shard_nodes += node_count

        if shard_start < len(graph_node_counts):
            shard_ranges.append((shard_start, len(graph_node_counts)))

        return shard_ranges

    def _iter_raw_chunks(self, path: Path, chunk_rows: int, dtype):
        for chunk in pd.read_csv(path, header=None, chunksize=chunk_rows):
            yield chunk.to_numpy(dtype=dtype, copy=False)

    def _take_rows_from_reader(self, reader, buffer, buffer_pos: int, nrows: int):
        parts = []
        rows_remaining = nrows

        while rows_remaining > 0:
            if buffer is None or buffer_pos >= len(buffer):
                try:
                    buffer = next(reader)
                except StopIteration as exc:
                    raise ValueError(f'原始文件行数不足，无法继续读取 {nrows} 行数据') from exc
                buffer_pos = 0

            take = min(rows_remaining, len(buffer) - buffer_pos)
            parts.append(buffer[buffer_pos:buffer_pos + take])
            buffer_pos += take
            rows_remaining -= take

        if len(parts) == 1:
            data = np.array(parts[0], copy=True)
        else:
            data = np.concatenate(parts, axis=0)
        return data, buffer, buffer_pos

    def _write_shards(
        self,
        graph_node_counts: np.ndarray,
        graph_edge_counts: np.ndarray,
        graph_labels: np.ndarray,
        node_slices: np.ndarray,
        feature_dim: int,
        shard_ranges: List[Tuple[int, int]],
    ) -> List[str]:
        node_features_path = self.filepath_path / NODE_FEATURES_FILE
        edges_path = self.filepath_path / EDGES_FILE

        feature_reader = self._iter_raw_chunks(node_features_path, self.FEATURE_CHUNK_ROWS, np.float32)
        edge_reader = self._iter_raw_chunks(edges_path, self.EDGE_CHUNK_ROWS, np.int64)
        feature_buffer = None
        feature_buffer_pos = 0
        edge_buffer = None
        edge_buffer_pos = 0
        shard_files: List[str] = []

        for shard_idx, (start_idx, end_idx) in enumerate(shard_ranges):
            shard_node_count = int(graph_node_counts[start_idx:end_idx].sum())
            shard_edge_count = int(graph_edge_counts[start_idx:end_idx].sum())

            feature_block, feature_buffer, feature_buffer_pos = self._take_rows_from_reader(
                feature_reader, feature_buffer, feature_buffer_pos, shard_node_count
            )
            if feature_block.ndim == 1:
                feature_block = feature_block.reshape(1, -1)
            if feature_block.shape[1] != feature_dim:
                raise ValueError(
                    f'特征维度不一致：期望 {feature_dim}，实际 {feature_block.shape[1]}'
                )

            if shard_edge_count > 0:
                edge_block, edge_buffer, edge_buffer_pos = self._take_rows_from_reader(
                    edge_reader, edge_buffer, edge_buffer_pos, shard_edge_count
                )
                if edge_block.ndim == 1:
                    edge_block = edge_block.reshape(1, -1)
            else:
                edge_block = np.empty((0, 2), dtype=np.int64)

            data_list = []
            node_cursor = 0
            edge_cursor = 0

            for graph_idx in range(start_idx, end_idx):
                node_count = int(graph_node_counts[graph_idx])
                edge_count = int(graph_edge_counts[graph_idx])
                global_node_start = int(node_slices[graph_idx])

                graph_x = np.array(feature_block[node_cursor:node_cursor + node_count], copy=True, dtype=np.float32)

                if edge_count > 0:
                    graph_edges = np.array(
                        edge_block[edge_cursor:edge_cursor + edge_count],
                        copy=True,
                        dtype=np.int64,
                    )
                    graph_edges -= global_node_start
                    edge_index = torch.from_numpy(graph_edges.T.copy()).long()
                else:
                    edge_index = torch.empty((2, 0), dtype=torch.long)

                data = Data(
                    x=torch.from_numpy(graph_x).float(),
                    edge_index=edge_index,
                    y=torch.tensor([float(graph_labels[graph_idx])], dtype=torch.float),
                )
                data_list.append(data)

                node_cursor += node_count
                edge_cursor += edge_count

            if node_cursor != shard_node_count or edge_cursor != shard_edge_count:
                raise ValueError(
                    f'shard {shard_idx:04d} 切分失败：节点游标 {node_cursor}/{shard_node_count}，'
                    f'边游标 {edge_cursor}/{shard_edge_count}'
                )

            shard_name = f'shard_{shard_idx:04d}.pt'
            shard_path = Path(self.processed_dir) / shard_name
            torch.save(data_list, shard_path)
            shard_files.append(shard_name)

        return shard_files


class POIDatset(ShardedTxtGraphDataset):
    def __init__(
        self,
        root=DATASET_ROOT,
        filepath=POI_RAW_DIR,
        name='POI',
        use_edge_attr=True,
        transform=None,
        pre_transform=None,
        pre_filter=None,
    ):
        super().__init__(
            root=root,
            filepath=filepath,
            name=name,
            shard_graph_size=256,
            shard_node_budget=60_000,
            use_edge_attr=use_edge_attr,
            transform=transform,
            pre_transform=pre_transform,
            pre_filter=pre_filter,
        )


class ImageDatset(ShardedTxtGraphDataset):
    def __init__(
        self,
        root=DATASET_ROOT,
        filepath=IMAGE_RAW_DIR,
        name='Image',
        use_edge_attr=True,
        transform=None,
        pre_transform=None,
        pre_filter=None,
    ):
        super().__init__(
            root=root,
            filepath=filepath,
            name=name,
            shard_graph_size=32,
            shard_node_budget=500_000,
            use_edge_attr=use_edge_attr,
            transform=transform,
            pre_transform=pre_transform,
            pre_filter=pre_filter,
        )


def _detect_csv_has_header(filepath: Path) -> bool:
    """检测 CSV 第一行是否为表头（非纯数值）"""
    first_row = pd.read_csv(filepath, header=None, nrows=1)
    first_cell = str(first_row.iloc[0, 0]).strip()
    # 表头通常是英文列名（如 UID, carbon_emission）
    return not first_cell.replace('.', '').replace('-', '').replace('e', '').replace('E', '').isdigit()


def load_street_data(edge_file, feature_file, train_file, test_file):
    edges_df = pd.read_csv(edge_file, header=None)
    edges = torch.tensor(edges_df.values, dtype=torch.long).t().contiguous()

    # 智能检测表头并处理特征文件
    has_header = _detect_csv_has_header(feature_file)
    header_row = 0 if has_header else None
    labels_df = pd.read_csv(feature_file, header=header_row, low_memory=False)

    # 确定目标列索引
    target_col = STREET_TARGET_COLUMN_INDEX
    if has_header:
        # 尝试按列名找到 carbon_emission
        cols_lower = [str(c).lower().strip() for c in labels_df.columns]
        if 'carbon_emission' in cols_lower:
            target_col = cols_lower.index('carbon_emission')

    if target_col < 0 or target_col >= labels_df.shape[1]:
        raise ValueError(
            f'MGNN_STREET_TARGET_COLUMN_INDEX={target_col} 超出范围，'
            f'当前特征列数为 {labels_df.shape[1]}'
        )
    raw_y = pd.to_numeric(labels_df.iloc[:, target_col], errors='coerce').fillna(0).values
    y = torch.tensor(raw_y, dtype=torch.float)

    train_df = pd.read_csv(train_file, header=None)
    train_mask = torch.tensor(pd.to_numeric(train_df.iloc[:, 0], errors='coerce').fillna(0).values, dtype=torch.long)

    test_df = pd.read_csv(test_file, header=None)
    test_mask = torch.tensor(pd.to_numeric(test_df.iloc[:, 0], errors='coerce').fillna(0).values, dtype=torch.long)

    data = Data(edge_index=edges, y=y)
    data.train_mask = train_mask
    data.test_mask = test_mask
    return data


street_data = load_street_data(
    STREET_EDGE_CSV,
    STREET_FEATURE_CSV,
    STREET_TRAIN_CSV,
    STREET_TEST_CSV,
)
