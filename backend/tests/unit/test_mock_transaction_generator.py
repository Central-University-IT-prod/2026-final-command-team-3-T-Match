from backend.src.infra.utils.mock_transaction_generator import MockTransactionGenerator
from backend.src.models.users import UserGender


def test_mock_transaction_generator_uses_fallback_catalog_when_csv_missing():
    generator = MockTransactionGenerator(csv_path="/tmp/definitely-missing-transactions.csv")

    transactions = generator.generate_for_user("user-1", UserGender.MALE, count=10)

    assert len(transactions) == 10
    assert all(transaction.merchant_nm for transaction in transactions)
    assert len({transaction.transaction_rk for transaction in transactions}) == 10
    assert len({transaction.party_rk for transaction in transactions}) == 1


def test_mock_transaction_generator_reads_templates_from_csv(tmp_path):
    csv_path = tmp_path / "templates.csv"
    csv_path.write_text(
        "\n".join(
            [
                "real_transaction_dttm,party_rk,transaction_rk,merchant_type_code,merchant_nm,category_nm",
                "2025-02-16 11:45:44,party-1,tx-1,5722,ELEKOM,Дом/Ремонт",
                "2025-02-08 16:07:09,party-2,tx-2,5992,flowwow,Цветы",
            ]
        ),
        encoding="utf-8",
    )

    generator = MockTransactionGenerator(csv_path=str(csv_path))
    transactions = generator.generate_for_user("user-2", UserGender.FEMALE, count=10)

    merchant_names = {transaction.merchant_nm for transaction in transactions}
    assert merchant_names.issubset({"ELEKOM", "flowwow"})
    assert len(transactions) == 10
