"""面程 · 招聘会面谈路线推荐。按命令和资源名称注册业务入口。"""
from domain import register_handler
from domain import exhibit_handler
from domain import queueup_handler
from domain import itinerary_handler
from domain import checkin_handler

ACTIONS = {
    'register': register_handler,
    'exhibit': exhibit_handler,
    'queueup': queueup_handler,
    'itinerary': itinerary_handler,
    'checkin': checkin_handler,
}
TABLES = {module.TABLE: module.Model for module in ACTIONS.values()}
NAME = '面程 · 招聘会面谈路线推荐'
