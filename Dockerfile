# 1. 使用你本地已拉取的精简版 Python 镜像
FROM python:3.12-slim

# 2. 设定容器内工作目录
WORKDIR /app

# 3. 先单独拷贝依赖清单并换清华源安装（利用层缓存）
ARG PIP_INDEX_URL=https://pypi.org/simple
COPY requirements.txt .
RUN pip install --no-cache-dir -i ${PIP_INDEX_URL} -r requirements.txt

# 4. 再拷贝项目全部代码（点号代表当前目录）
COPY . .

# 5. 声明端口并写明启动命令（CMD 必须使用双引号 JSON 数组格式）
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]