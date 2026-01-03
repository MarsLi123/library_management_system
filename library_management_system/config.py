import os


class Config:
    # ========== MySQL 配置（请根据你的Navicat信息修改） ==========
    MYSQL_HOST = "127.0.0.1"  # MySQL主机（本地默认127.0.0.1）
    MYSQL_PORT = 3306  # MySQL端口（默认3306）
    MYSQL_USER = "root"  # MySQL用户名（Navicat登录名）
    MYSQL_PASSWORD = "123456"  # 替换为你的Navicat登录密码
    MYSQL_DB = "library_system"  # 数据库名（自动创建）

    # MySQL连接URI（pymysql驱动）
    SQLALCHEMY_DATABASE_URI = f"mysql+pymysql://{MYSQL_USER}:{MYSQL_PASSWORD}@{MYSQL_HOST}:{MYSQL_PORT}/{MYSQL_DB}?charset=utf8mb4"
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Flask密钥（生产环境请修改）
    SECRET_KEY = "library_management_system_2024_secure_key"

    # 静态文件和模板配置
    STATIC_FOLDER = os.path.join(os.path.abspath(os.path.dirname(__file__)), 'static')
    TEMPLATES_FOLDER = os.path.join(os.path.abspath(os.path.dirname(__file__)), 'templates')

    # 允许上传文件大小
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024