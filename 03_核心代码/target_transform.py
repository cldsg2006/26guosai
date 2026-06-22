import torch


class BaseTargetTransform:
    name = "base"

    def forward(self, y_carbon: torch.Tensor) -> torch.Tensor:
        raise NotImplementedError

    def inverse(self, y_transformed: torch.Tensor) -> torch.Tensor:
        raise NotImplementedError

    def describe(self) -> str:
        return self.name


class BaseTargetProcessor:
    name = "base"

    def fit(self, y_carbon: torch.Tensor) -> "BaseTargetProcessor":
        return self

    def process(self, y_carbon: torch.Tensor) -> torch.Tensor:
        raise NotImplementedError

    def describe(self) -> str:
        return self.name


class IdentityTargetTransform(BaseTargetTransform):
    name = "none"

    def forward(self, y_carbon: torch.Tensor) -> torch.Tensor:
        return y_carbon

    def inverse(self, y_transformed: torch.Tensor) -> torch.Tensor:
        return y_transformed


class SqrtTargetTransform(BaseTargetTransform):
    name = "sqrt"

    def forward(self, y_carbon: torch.Tensor) -> torch.Tensor:
        return torch.sqrt(y_carbon.clamp(min=0) * 1_000_000.0)

    def inverse(self, y_transformed: torch.Tensor) -> torch.Tensor:
        return (y_transformed.clamp(min=0) ** 2) / 1_000_000.0


class Log1pTargetTransform(BaseTargetTransform):
    name = "log1p"

    def forward(self, y_carbon: torch.Tensor) -> torch.Tensor:
        return torch.log1p(y_carbon.clamp(min=0))

    def inverse(self, y_transformed: torch.Tensor) -> torch.Tensor:
        return torch.expm1(y_transformed)


class IdentityTargetProcessor(BaseTargetProcessor):
    name = "none"

    def process(self, y_carbon: torch.Tensor) -> torch.Tensor:
        return y_carbon


class UpperWinsorizeTargetProcessor(BaseTargetProcessor):
    def __init__(self, quantile: float):
        if not 0.0 < quantile <= 1.0:
            raise ValueError(f"winsorize quantile 必须在 (0, 1]，当前为 {quantile}")
        self.quantile = float(quantile)
        self.clip_value = None
        self.name = f"winsorize_upper@p{self.quantile:.4f}"

    def fit(self, y_carbon: torch.Tensor) -> "UpperWinsorizeTargetProcessor":
        self.clip_value = torch.quantile(y_carbon.float(), self.quantile).detach()
        return self

    def process(self, y_carbon: torch.Tensor) -> torch.Tensor:
        if self.clip_value is None:
            raise RuntimeError("winsorize processor 尚未 fit，不能直接 process")
        return torch.clamp(y_carbon, max=float(self.clip_value.item()))

    def describe(self) -> str:
        clip_str = "unset" if self.clip_value is None else f"{float(self.clip_value.item()):.6f}"
        return f"{self.name}, clip<={clip_str}"


def create_target_transform(name: str) -> BaseTargetTransform:
    normalized_name = (name or "sqrt").strip().lower()
    transform_map = {
        "none": IdentityTargetTransform,
        "identity": IdentityTargetTransform,
        "sqrt": SqrtTargetTransform,
        "log1p": Log1pTargetTransform,
        "log": Log1pTargetTransform,
    }
    if normalized_name not in transform_map:
        valid = ", ".join(sorted(transform_map))
        raise ValueError(f"不支持的目标变换: {name}，可选值: {valid}")
    return transform_map[normalized_name]()


def create_target_processor(name: str, quantile: float = 1.0) -> BaseTargetProcessor:
    normalized_name = (name or "none").strip().lower()
    if normalized_name in {"none", "identity"}:
        return IdentityTargetProcessor()
    if normalized_name in {"winsorize", "winsorize_upper", "cap", "clip"}:
        return UpperWinsorizeTargetProcessor(quantile=quantile)
    raise ValueError(
        "不支持的目标处理器: "
        f"{name}，可选值: none, winsorize, winsorize_upper, cap, clip"
    )
