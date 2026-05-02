codeunit 60100 "X-File Subscriber"
{
    [EventSubscriber(ObjectType::Codeunit, Codeunit::"X-File Publisher", 'OnSomethingHappened', '', false, false)]
    local procedure OnSomethingHappenedSub(Param: Integer)
    begin
        Codeunit.Run(60001);
    end;
}
